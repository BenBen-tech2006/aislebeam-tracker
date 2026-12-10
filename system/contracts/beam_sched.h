/*
 * beam_sched.h — AisleBeam contract v1: gói UDP lịch beam gNB -> MCU nút.
 * Little-endian, không padding. Cổng UDP mặc định 50050. Chi tiết: README.md mục 4.
 *
 *   Header 8 byte | entry 6 byte x count (1..32) ; tối đa 200 byte
 *
 * Numerology mu=1: 20 slot/frame, slot 0.5 ms. Slot tuyệt đối = sfn*20 + slot,
 * quay vòng ở 20480 (10.24 s). gNB gửi trước ~4 slot; MCU nhận mục có
 * khoảng cách tới slot hiện tại trong [1, BS_MAX_LEAD_SLOTS], ngoài ra đếm "late".
 */
#ifndef AISLEBEAM_BEAM_SCHED_H
#define AISLEBEAM_BEAM_SCHED_H

#include <stdint.h>

#define BS_MAGIC            0xAB5Au   /* trên dây: 5A AB */
#define BS_VERSION          1u
#define BS_UDP_PORT         50050u
#define BS_SLOTS_PER_FRAME  20u
#define BS_SFN_MOD          1024u
#define BS_ABS_SLOT_MOD     (BS_SFN_MOD * BS_SLOTS_PER_FRAME)  /* 20480 */
#define BS_MAX_ENTRIES      32u
#define BS_MAX_LEAD_SLOTS   64u
#define BS_BEAM_KEEP        0xFEu  /* giữ beam hiện tại, vẫn là lịch hợp lệ */
#define BS_BEAM_IDLE        0xFFu  /* slot không có UE của nút: giữ beam, không tính lỡ */

#if defined(__GNUC__)
#define BS_PACKED __attribute__((packed))
#else
#define BS_PACKED
#endif

typedef struct BS_PACKED {
    uint16_t magic;   /* BS_MAGIC */
    uint8_t  ver;     /* BS_VERSION */
    uint8_t  node;    /* 1..99, N3 -> 3 */
    uint16_t seq;     /* đếm gói, quay vòng */
    uint8_t  count;   /* số entry, 1..BS_MAX_ENTRIES */
    uint8_t  flags;   /* dự trữ, = 0 */
} bs_header_t;

typedef struct BS_PACKED {
    uint16_t sfn;     /* 0..1023 */
    uint8_t  slot;    /* 0..19 */
    uint8_t  beam;    /* 0..7 beam_idx, hoặc BS_BEAM_KEEP / BS_BEAM_IDLE */
    uint16_t rnti;    /* chỉ để log; 0 = không có */
} bs_entry_t;

#if defined(__STDC_VERSION__) && __STDC_VERSION__ >= 201112L
_Static_assert(sizeof(bs_header_t) == 8, "bs_header_t phải 8 byte");
_Static_assert(sizeof(bs_entry_t) == 6, "bs_entry_t phải 6 byte");
#endif

static inline uint16_t bs_abs_slot(uint16_t sfn, uint8_t slot)
{
    return (uint16_t)(sfn * BS_SLOTS_PER_FRAME + slot);
}

/* Khoảng cách (slot) từ now tới target theo vòng 20480; âm = đã qua. */
static inline int32_t bs_slot_diff(uint16_t target_abs, uint16_t now_abs)
{
    int32_t d = (int32_t)target_abs - (int32_t)now_abs;
    if (d > (int32_t)(BS_ABS_SLOT_MOD / 2)) d -= BS_ABS_SLOT_MOD;
    if (d < -(int32_t)(BS_ABS_SLOT_MOD / 2)) d += BS_ABS_SLOT_MOD;
    return d;
}

/* Kiểm header + độ dài gói; trả 0 nếu hợp lệ cho nút my_node. */
static inline int bs_check(const uint8_t *buf, uint16_t len, uint8_t my_node)
{
    const bs_header_t *h = (const bs_header_t *)buf;  /* MCU Cortex-M7 cho phép truy cập lệch */
    if (len < sizeof(bs_header_t)) return -1;
    if (h->magic != BS_MAGIC || h->ver != BS_VERSION) return -2;
    if (h->node != my_node) return -3;
    if (h->count == 0 || h->count > BS_MAX_ENTRIES) return -4;
    if (len != sizeof(bs_header_t) + (uint16_t)h->count * sizeof(bs_entry_t)) return -5;
    return 0;
}

#endif /* AISLEBEAM_BEAM_SCHED_H */
