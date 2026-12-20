#ifndef AISLEBEAM_RESCUE_CORE_H
#define AISLEBEAM_RESCUE_CORE_H

#include <stdbool.h>
#include <stdint.h>
#include "rescue_hal.h"

#ifdef __cplusplus
extern "C" {
#endif

/* Các hằng số & ngưỡng bám sát T-016 và data/rescue/rescue.json (không tự đặt số khác) */
#define RESCUE_NUM_NODES           3U
#define RESCUE_K_BEAMS_PER_NODE    2U      /* K = 2 beam đồng thời mỗi nút (dual-pol) */
#define RESCUE_MAX_ROBOTS_PER_BEAM 4U      /* ≤ 4 robot dùng chung 1 beam */
#define RESCUE_MAX_ACTIVE_ROBOTS   24U
#define RESCUE_FIFO_CAP            32U

#define RESCUE_MIN_ETA_EXIT_S      3.0f    /* Bỏ qua nếu robot sắp ra vùng < 3 s */
#define RESCUE_MAX_POS_AGE_MS      3000U   /* Vị trí quá cũ > 3 s (chờ Ben xác nhận) */
#define RESCUE_SINR_MIN_OK_DB      3.0f    /* Không cải thiện (< 3 dB) → thử beam hạng 2 */
#define RESCUE_SINR_RELEASE_DB     6.0f    /* Nhả beam khi ≥ 6 dB giữ liên tục 1 s */
#define RESCUE_RELEASE_HOLD_MS     1000U   /* 1 s giữ ≥ 6 dB */
#define RESCUE_TIMEOUT_MS          60000U  /* Timeout dự phòng 60 s */
#define RESCUE_TRACKER_TIMEOUT_MS  5000U   /* Mất tracker > 5 s → nhả hết, về NGHỈ */

typedef enum {
    RESCUE_STATE_IDLE = 0,
    RESCUE_STATE_RESCUING = 1
} rescue_sys_state_t;

typedef enum {
    RESCUE_EV_LOST = 0,
    RESCUE_EV_RECOVERED = 1
} rescue_event_type_t;

typedef enum {
    RESCUE_OK = 0,
    RESCUE_IGNORED_EXITING,
    RESCUE_IGNORED_STALE_POS,
    RESCUE_QUEUED_FIFO,
    RESCUE_ERR_INVALID_CELL,
    RESCUE_ERR_SP8T_FAULT,
    RESCUE_ERR_QUEUE_FULL
} rescue_result_t;

typedef struct {
    uint16_t agv_id;       /* VD: 17 cho AGV-17 */
    float x_m;
    float y_m;
    uint32_t pos_age_ms;   /* Tuổi vị trí cuối (ms) */
    float eta_exit_s;      /* Thời gian ước tính rời vùng (<0 nếu không có) */
    rescue_event_type_t event;
} rescue_alert_t;

typedef struct {
    bool active;
    uint8_t beam_idx;      /* 0..6 */
    uint8_t robot_count;   /* 0..4 */
} rescue_beam_slot_t;

typedef struct {
    bool active;
    uint16_t agv_id;
    uint8_t node;
    uint8_t pol;
    uint8_t beam_idx;
    bool tried_beam2;
    uint32_t start_ms;
    bool above_rel_thresh;
    uint32_t above_rel_since_ms;
} rescue_robot_session_t;

typedef struct {
    uint16_t agv_id;
    float x_m;
    float y_m;
    uint32_t enqueued_ms;
} rescue_fifo_item_t;

typedef struct {
    rescue_hal_t hal;
    rescue_sys_state_t state;
    uint32_t last_tracker_ms;
    bool tracker_seen;

    rescue_beam_slot_t slots[RESCUE_NUM_NODES][RESCUE_K_BEAMS_PER_NODE];
    rescue_robot_session_t sessions[RESCUE_MAX_ACTIVE_ROBOTS];

    rescue_fifo_item_t fifo[RESCUE_FIFO_CAP];
    uint8_t fifo_head;
    uint8_t fifo_count;

    /* Bộ đếm thống kê & lỗi phục vụ test / telemetry */
    uint32_t cnt_beams_on;
    uint32_t cnt_beam2_switches;
    uint32_t cnt_releases_recovered;
    uint32_t cnt_releases_timeout;
    uint32_t cnt_err_invalid_cell;
    uint32_t cnt_err_sp8t;
    uint32_t cnt_tracker_timeouts;
} rescue_core_t;

void rescue_core_init(rescue_core_t *core, const rescue_hal_t *hal);
void rescue_core_tracker_heartbeat(rescue_core_t *core);
rescue_result_t rescue_core_on_alert(rescue_core_t *core, const rescue_alert_t *alert);
void rescue_core_on_sinr(rescue_core_t *core, uint16_t agv_id, float sinr_db);
void rescue_core_tick(rescue_core_t *core);
uint8_t rescue_core_active_beams(const rescue_core_t *core);

#ifdef __cplusplus
}
#endif

#endif /* AISLEBEAM_RESCUE_CORE_H */
