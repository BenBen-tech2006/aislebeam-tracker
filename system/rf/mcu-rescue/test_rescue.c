#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "rescue_core.h"
#include "rescue_table.h"

typedef struct {
    uint32_t clock_ms;
    uint8_t sp8t_state[RESCUE_NUM_NODES][RESCUE_K_BEAMS_PER_NODE];
    bool inject_sp8t_fault;
    uint32_t sp8t_calls;
} mock_hw_t;

static int mock_sp8t_set(void *ctx, uint8_t node, uint8_t pol, uint8_t code) {
    mock_hw_t *hw = (mock_hw_t *)ctx;
    hw->sp8t_calls++;
    if (hw->inject_sp8t_fault) return -1;
    hw->sp8t_state[node][pol] = code;
    return 0;
}

static uint32_t mock_now_ms(void *ctx) {
    return ((mock_hw_t *)ctx)->clock_ms;
}

static void init_mock(rescue_core_t *core, mock_hw_t *hw) {
    memset(hw, 0, sizeof(*hw));
    rescue_hal_t hal = { hw, mock_sp8t_set, mock_now_ms, NULL };
    rescue_core_init(core, &hal);
}

/* 1. Test 3 sự kiện mẫu từ data/rescue/rescue.json (AGV-11 tốt, AGV-04 trung bình, AGV-28 kém) */
static void test_three_sample_events(void) {
    rescue_core_t core;
    mock_hw_t hw;
    init_mock(&core, &hw);

    assert(core.state == RESCUE_STATE_IDLE);
    assert(rescue_core_active_beams(&core) == 0U);

    struct {
        const char *label;
        uint16_t agv;
        float x, y;
        float sinr_after;
        float sinr_exit;
    } samples[3] = {
        { "Tot (p90) AGV-11",        11, 38.8f, 14.45f,  6.5f,  9.2f },
        { "Trung binh (p50) AGV-04",  4, 38.8f, 17.17f,  4.2f,  7.5f },
        { "Kem (p10) AGV-28",        28, 38.8f, 16.00f,  1.2f,  8.1f }, /* SINR < 3 dB -> kich hoat beam hang 2 */
    };

    for (int i = 0; i < 3; i++) {
        hw.clock_ms += 1000U;
        rescue_alert_t ev = { samples[i].agv, samples[i].x, samples[i].y, 300U, 15.0f, RESCUE_EV_LOST };
        assert(rescue_core_on_alert(&core, &ev) == RESCUE_OK);
        assert(core.state == RESCUE_STATE_RESCUING);
        assert(rescue_core_active_beams(&core) == 1U);

        /* Phan hoi SINR sau khi bat beam */
        hw.clock_ms += 500U;
        rescue_core_on_sinr(&core, samples[i].agv, samples[i].sinr_after);

        /* Sau khi robot ra khoi vung (>= 6 dB giu lien tuc 1 s) -> nha beam ve IDLE */
        hw.clock_ms += 500U;
        rescue_core_on_sinr(&core, samples[i].agv, samples[i].sinr_exit);
        hw.clock_ms += 1000U;
        rescue_core_on_sinr(&core, samples[i].agv, samples[i].sinr_exit);

        assert(rescue_core_active_beams(&core) == 0U);
        assert(core.state == RESCUE_STATE_IDLE);
        printf("[PASS] Sample event %d: %s -> rescued & released cleanly\n", i + 1, samples[i].label);
    }
    assert(core.cnt_beam2_switches >= 1U); /* AGV-28 kich hoat beam hang 2 */
}

/* 2. Test ca 10 robot cùng mất sóng (gộp ≤4/beam, K=2 dual-pol, nút dự phòng, FIFO, rút FIFO) */
static void test_ten_robots_concurrent(void) {
    rescue_core_t core;
    mock_hw_t hw;
    init_mock(&core, &hw);

    /* 10 robot ở các vị trí lối đi khác nhau mất sóng cùng lúc */
    const float coords[10][2] = {
        { 20.5f, 15.0f }, { 20.5f, 16.0f }, { 20.5f, 17.0f }, { 20.5f, 18.0f }, /* 4 robot gop chung 1 beam */
        { 20.5f, 19.0f }, /* robot thu 5 o cung o -> khe pol thu 2 */
        { 38.8f, 14.0f }, { 38.8f, 20.0f }, { 38.8f, 25.0f },
        { 11.5f, 12.0f }, { 47.5f, 28.0f }
    };

    uint8_t ok_cnt = 0U, fifo_cnt = 0U;
    for (int i = 0; i < 10; i++) {
        rescue_alert_t ev = { (uint16_t)(100 + i), coords[i][0], coords[i][1], 200U, 20.0f, RESCUE_EV_LOST };
        rescue_result_t r = rescue_core_on_alert(&core, &ev);
        if (r == RESCUE_OK) ok_cnt++;
        else if (r == RESCUE_QUEUED_FIFO) fifo_cnt++;
        else assert(0 && "Unexpected error in 10-robot test");
    }

    assert(ok_cnt + fifo_cnt == 10U);
    assert(rescue_core_active_beams(&core) <= RESCUE_NUM_NODES * RESCUE_K_BEAMS_PER_NODE);
    printf("[PASS] 10 robots concurrent: %u active immediately, %u queued FIFO, %u active beams\n",
           ok_cnt, fifo_cnt, rescue_core_active_beams(&core));

    /* Nhả lần lượt tất cả 10 robot bằng RECOVERED -> hệ thống phải về IDLE sạch */
    for (int i = 0; i < 10; i++) {
        hw.clock_ms += 500U;
        rescue_alert_t rec = { (uint16_t)(100 + i), coords[i][0], coords[i][1], 100U, 0.0f, RESCUE_EV_RECOVERED };
        assert(rescue_core_on_alert(&core, &rec) == RESCUE_OK);
    }
    assert(rescue_core_active_beams(&core) == 0U);
    assert(core.fifo_count == 0U);
    assert(core.state == RESCUE_STATE_IDLE);
    printf("[PASS] 10 robots all recovered -> 0 active beams, FIFO empty, IDLE\n");
}

/* 3. Test ca mất tracker (> 5 s) + lọc < 3 s + ô kệ + timeout 60 s + lỗi SP8T */
static void test_faults_and_tracker_loss(void) {
    rescue_core_t core;
    mock_hw_t hw;
    init_mock(&core, &hw);

    /* Bo qua robot sap ra khoi vung (< 3 s) */
    rescue_alert_t exiting = { 1, 38.8f, 15.0f, 100U, 2.0f, RESCUE_EV_LOST };
    assert(rescue_core_on_alert(&core, &exiting) == RESCUE_IGNORED_EXITING);

    /* Bo qua vi tri qua cu (> 3000 ms) */
    rescue_alert_t stale = { 2, 38.8f, 15.0f, 4500U, 15.0f, RESCUE_EV_LOST };
    assert(rescue_core_on_alert(&core, &stale) == RESCUE_IGNORED_STALE_POS);

    /* O trong ke (x=4.5, y=15.0 la day ke 1: x=4.0..5.2, y=5..33) */
    rescue_alert_t in_rack = { 3, 4.5f, 15.0f, 100U, 15.0f, RESCUE_EV_LOST };
    assert(rescue_core_on_alert(&core, &in_rack) == RESCUE_ERR_INVALID_CELL);
    assert(core.cnt_err_invalid_cell == 1U);

    /* Loi SP8T khong phan hoi */
    hw.inject_sp8t_fault = true;
    rescue_alert_t sp_ev = { 4, 38.8f, 15.0f, 100U, 15.0f, RESCUE_EV_LOST };
    assert(rescue_core_on_alert(&core, &sp_ev) == RESCUE_ERR_SP8T_FAULT);
    assert(core.cnt_err_sp8t >= 1U);
    hw.inject_sp8t_fault = false;

    /* Ca mat tracker > 5 s: dang cuu 1 robot, khong co tin > 5000 ms -> nha het ve IDLE */
    rescue_alert_t ok_ev = { 5, 38.8f, 15.0f, 100U, 20.0f, RESCUE_EV_LOST };
    assert(rescue_core_on_alert(&core, &ok_ev) == RESCUE_OK);
    assert(rescue_core_active_beams(&core) == 1U);
    hw.clock_ms += 5500U;
    rescue_core_tick(&core);
    assert(rescue_core_active_beams(&core) == 0U);
    assert(core.state == RESCUE_STATE_IDLE);
    assert(core.cnt_tracker_timeouts == 1U);
    for (uint8_t n = 0U; n < RESCUE_NUM_NODES; n++) {
        for (uint8_t p = 0U; p < RESCUE_K_BEAMS_PER_NODE; p++) {
            assert(hw.sp8t_state[n][p] == RESCUE_SP8T_CODE_OFF);
        }
    }
    printf("[PASS] Tracker lost (>5 s) -> all SP8Ts OFF (B7 load), state IDLE\n");

    /* Ca timeout du phong 60 s (co heartbeat tracker deu dan) */
    assert(rescue_core_on_alert(&core, &ok_ev) == RESCUE_OK);
    for (int s = 0; s < 61; s++) {
        hw.clock_ms += 1000U;
        rescue_core_tracker_heartbeat(&core);
        rescue_core_tick(&core);
    }
    assert(rescue_core_active_beams(&core) == 0U);
    assert(core.cnt_releases_timeout == 1U);
    printf("[PASS] 60 s fallback timeout -> beam released cleanly\n");
}

int main(void) {
    test_three_sample_events();
    test_ten_robots_concurrent();
    test_faults_and_tracker_loss();
    printf("ALL MCU RESCUE C TESTS PASSED!\n");
    return 0;
}
