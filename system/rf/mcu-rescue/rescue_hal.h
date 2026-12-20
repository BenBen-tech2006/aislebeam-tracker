#ifndef AISLEBEAM_RESCUE_HAL_H
#define AISLEBEAM_RESCUE_HAL_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define RESCUE_NUM_BEAMS   7U
#define RESCUE_BEAM_OFF    0xFFU

/* Ánh xạ 7 beam B (0..6) → cổng Butler (B6, B2, B4, B8, B1, B5, B3; B7 nối tải 50 Ω, không phát)
 * → mã điều khiển 3 bit cho IC SP8T.
 * LƯU Ý: Mã 3 bit bên dưới là giá trị tạm theo số cổng (B1..B8 -> 0..7) — CHỜ BEN CHỐT KHI ĐO VNA! */
typedef struct {
    uint8_t beam_idx;       /* 0..6 theo góc tăng dần */
    const char *butler_port;/* "B6", "B2", "B4", "B8", "B1", "B5", "B3" */
    float angle_deg;        /* -47.5 .. +47.5 deg */
    uint8_t sp8t_code_3bit; /* 0..7 (chờ Ben chốt khi đo VNA) */
} rescue_beam_hw_t;

static const rescue_beam_hw_t RESCUE_BEAM_HW_MAP[RESCUE_NUM_BEAMS] = {
    { 0U, "B6", -47.5f, 5U }, /* B6 - chờ Ben chốt khi đo VNA */
    { 1U, "B2", -30.0f, 1U }, /* B2 - chờ Ben chốt khi đo VNA */
    { 2U, "B4", -14.6f, 3U }, /* B4 - chờ Ben chốt khi đo VNA */
    { 3U, "B8",   0.0f, 7U }, /* B8 - chờ Ben chốt khi đo VNA */
    { 4U, "B1", +14.6f, 0U }, /* B1 - chờ Ben chốt khi đo VNA */
    { 5U, "B5", +30.0f, 4U }, /* B5 - chờ Ben chốt khi đo VNA */
    { 6U, "B3", +47.5f, 2U }, /* B3 - chờ Ben chốt khi đo VNA */
};

/* Cổng tải 50 Ω (B7) khi tắt phát / trạng thái NGHỈ — chờ Ben chốt khi đo VNA */
#define RESCUE_SP8T_CODE_OFF  6U /* B7 -> tải 50 Ω (chờ Ben chốt khi đo VNA) */

typedef struct {
    void *user_ctx;
    /* Điều khiển công tắc SP8T của nút `node` (0..2), phân cực `pol` (0..1) sang `code_3bit` (0..7).
     * Trả 0 nếu OK, < 0 nếu SP8T không phản hồi / lỗi phần cứng. */
    int (*sp8t_set)(void *user_ctx, uint8_t node, uint8_t pol, uint8_t code_3bit);
    /* Thời gian đơn điệu (ms), ví dụ HAL_GetTick() trên STM32. */
    uint32_t (*now_ms)(void *user_ctx);
    /* Tuỳ chọn: ghi log sự kiện (UART / console). Có thể để NULL. */
    void (*log_fn)(void *user_ctx, const char *msg);
} rescue_hal_t;

static inline uint8_t rescue_beam_to_sp8t_code(uint8_t beam_idx) {
    if (beam_idx < RESCUE_NUM_BEAMS) {
        return RESCUE_BEAM_HW_MAP[beam_idx].sp8t_code_3bit;
    }
    return RESCUE_SP8T_CODE_OFF;
}

#ifdef __cplusplus
}
#endif

#endif /* AISLEBEAM_RESCUE_HAL_H */
