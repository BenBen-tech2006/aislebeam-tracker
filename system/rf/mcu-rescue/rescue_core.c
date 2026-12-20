#include "rescue_core.h"
#include "rescue_table.h"
#include <string.h>

static uint32_t get_now(const rescue_core_t *c) {
    return (c->hal.now_ms) ? c->hal.now_ms(c->hal.user_ctx) : 0U;
}

static void emit_log(const rescue_core_t *c, const char *msg) {
    if (c->hal.log_fn) c->hal.log_fn(c->hal.user_ctx, msg);
}

static int hw_sp8t(const rescue_core_t *c, uint8_t node, uint8_t pol, uint8_t beam_idx) {
    if (!c->hal.sp8t_set) return 0;
    return c->hal.sp8t_set(c->hal.user_ctx, node, pol, rescue_beam_to_sp8t_code(beam_idx));
}

static void refresh_sys_state(rescue_core_t *c) {
    c->state = (rescue_core_active_beams(c) > 0U) ? RESCUE_STATE_RESCUING : RESCUE_STATE_IDLE;
}

static rescue_robot_session_t *find_session(rescue_core_t *c, uint16_t agv_id) {
    for (uint8_t i = 0U; i < RESCUE_MAX_ACTIVE_ROBOTS; i++) {
        if (c->sessions[i].active && c->sessions[i].agv_id == agv_id) return &c->sessions[i];
    }
    return NULL;
}

static rescue_robot_session_t *alloc_session(rescue_core_t *c) {
    for (uint8_t i = 0U; i < RESCUE_MAX_ACTIVE_ROBOTS; i++) {
        if (!c->sessions[i].active) return &c->sessions[i];
    }
    return NULL;
}

static bool fifo_push(rescue_core_t *c, uint16_t agv_id, float x_m, float y_m, uint32_t now) {
    for (uint8_t k = 0U; k < c->fifo_count; k++) {
        uint8_t idx = (uint8_t)((c->fifo_head + k) % RESCUE_FIFO_CAP);
        if (c->fifo[idx].agv_id == agv_id) {
            c->fifo[idx].x_m = x_m;
            c->fifo[idx].y_m = y_m;
            return true;
        }
    }
    if (c->fifo_count >= RESCUE_FIFO_CAP) return false;
    uint8_t tail = (uint8_t)((c->fifo_head + c->fifo_count) % RESCUE_FIFO_CAP);
    c->fifo[tail].agv_id = agv_id;
    c->fifo[tail].x_m = x_m;
    c->fifo[tail].y_m = y_m;
    c->fifo[tail].enqueued_ms = now;
    c->fifo_count++;
    return true;
}

static bool fifo_pop(rescue_core_t *c, rescue_fifo_item_t *out) {
    if (c->fifo_count == 0U) return false;
    *out = c->fifo[c->fifo_head];
    c->fifo_head = (uint8_t)((c->fifo_head + 1U) % RESCUE_FIFO_CAP);
    c->fifo_count--;
    return true;
}

static void fifo_remove(rescue_core_t *c, uint16_t agv_id) {
    if (c->fifo_count == 0U) return;
    rescue_fifo_item_t tmp[RESCUE_FIFO_CAP];
    uint8_t kept = 0U;
    for (uint8_t k = 0U; k < c->fifo_count; k++) {
        uint8_t idx = (uint8_t)((c->fifo_head + k) % RESCUE_FIFO_CAP);
        if (c->fifo[idx].agv_id != agv_id) tmp[kept++] = c->fifo[idx];
    }
    for (uint8_t k = 0U; k < kept; k++) c->fifo[k] = tmp[k];
    c->fifo_head = 0U;
    c->fifo_count = kept;
}

/* Cấp phát beam theo thứ tự ưu tiên lưu đồ:
 * (1) gộp vào beam đang bật cùng nút nếu < 4 robot;
 * (2) bật khe rảnh trên nút chính (K=2 dual-pol);
 * (3) thử nút dự phòng còn khe rảnh;
 * (4) hết chỗ -> trả RESCUE_QUEUED_FIFO (caller xếp FIFO). */
static rescue_result_t try_assign_beam(rescue_core_t *c, uint16_t agv_id, uint8_t pref_node, uint8_t pref_beam, uint32_t now) {
    /* 1. Gộp vào beam đang bật trên nút chính (≤ 4 robot/beam) */
    for (uint8_t p = 0U; p < RESCUE_K_BEAMS_PER_NODE; p++) {
        rescue_beam_slot_t *sl = &c->slots[pref_node][p];
        if (sl->active && sl->beam_idx == pref_beam && sl->robot_count < RESCUE_MAX_ROBOTS_PER_BEAM) {
            rescue_robot_session_t *s = alloc_session(c);
            if (!s) return RESCUE_ERR_QUEUE_FULL;
            memset(s, 0, sizeof(*s));
            s->active = true;
            s->agv_id = agv_id;
            s->node = pref_node;
            s->pol = p;
            s->beam_idx = pref_beam;
            s->start_ms = now;
            sl->robot_count++;
            refresh_sys_state(c);
            return RESCUE_OK;
        }
    }

    /* 2 & 3. Tìm khe rảnh trên nút chính trước, rồi tới các nút dự phòng */
    uint8_t order[RESCUE_NUM_NODES];
    order[0] = pref_node;
    order[1] = (uint8_t)((pref_node + 1U) % RESCUE_NUM_NODES);
    order[2] = (uint8_t)((pref_node + 2U) % RESCUE_NUM_NODES);

    bool sp8t_failed = false;
    for (uint8_t oi = 0U; oi < RESCUE_NUM_NODES; oi++) {
        uint8_t nd = order[oi];
        for (uint8_t p = 0U; p < RESCUE_K_BEAMS_PER_NODE; p++) {
            rescue_beam_slot_t *sl = &c->slots[nd][p];
            if (!sl->active) {
                if (hw_sp8t(c, nd, p, pref_beam) != 0) {
                    c->cnt_err_sp8t++;
                    sp8t_failed = true;
                    emit_log(c, "ERR: SP8T_FAULT");
                    continue;
                }
                rescue_robot_session_t *s = alloc_session(c);
                if (!s) return RESCUE_ERR_QUEUE_FULL;
                memset(s, 0, sizeof(*s));
                s->active = true;
                s->agv_id = agv_id;
                s->node = nd;
                s->pol = p;
                s->beam_idx = pref_beam;
                s->start_ms = now;
                sl->active = true;
                sl->beam_idx = pref_beam;
                sl->robot_count = 1U;
                c->cnt_beams_on++;
                refresh_sys_state(c);
                return RESCUE_OK;
            }
        }
    }

    return sp8t_failed ? RESCUE_ERR_SP8T_FAULT : RESCUE_QUEUED_FIFO;
}

static void drain_fifo(rescue_core_t *c, uint32_t now) {
    uint8_t attempts = c->fifo_count;
    while (attempts-- > 0U && c->fifo_count > 0U) {
        rescue_fifo_item_t item;
        if (!fifo_pop(c, &item)) break;
        uint8_t nd = 0U, bm = 0U;
        if (!rescue_lut_lookup(item.x_m, item.y_m, &nd, &bm)) continue;
        rescue_result_t r = try_assign_beam(c, item.agv_id, nd, bm, now);
        if (r == RESCUE_QUEUED_FIFO) {
            fifo_push(c, item.agv_id, item.x_m, item.y_m, item.enqueued_ms);
            break;
        }
    }
}

static void release_session(rescue_core_t *c, rescue_robot_session_t *s, uint32_t now, bool is_timeout) {
    if (!s || !s->active) return;
    rescue_beam_slot_t *sl = &c->slots[s->node][s->pol];
    if (sl->robot_count > 0U) sl->robot_count--;
    if (sl->robot_count == 0U && sl->active) {
        (void)hw_sp8t(c, s->node, s->pol, RESCUE_BEAM_OFF);
        sl->active = false;
        sl->beam_idx = RESCUE_BEAM_OFF;
    }
    s->active = false;
    if (is_timeout) c->cnt_releases_timeout++;
    else c->cnt_releases_recovered++;
    refresh_sys_state(c);
    drain_fifo(c, now);
}

static void release_all_to_idle(rescue_core_t *c) {
    for (uint8_t n = 0U; n < RESCUE_NUM_NODES; n++) {
        for (uint8_t p = 0U; p < RESCUE_K_BEAMS_PER_NODE; p++) {
            if (c->slots[n][p].active) {
                (void)hw_sp8t(c, n, p, RESCUE_BEAM_OFF);
            }
            c->slots[n][p].active = false;
            c->slots[n][p].beam_idx = RESCUE_BEAM_OFF;
            c->slots[n][p].robot_count = 0U;
        }
    }
    memset(c->sessions, 0, sizeof(c->sessions));
    c->fifo_head = 0U;
    c->fifo_count = 0U;
    c->state = RESCUE_STATE_IDLE;
}

void rescue_core_init(rescue_core_t *core, const rescue_hal_t *hal) {
    memset(core, 0, sizeof(*core));
    if (hal) core->hal = *hal;
    core->state = RESCUE_STATE_IDLE;
    for (uint8_t n = 0U; n < RESCUE_NUM_NODES; n++) {
        for (uint8_t p = 0U; p < RESCUE_K_BEAMS_PER_NODE; p++) {
            core->slots[n][p].beam_idx = RESCUE_BEAM_OFF;
            (void)hw_sp8t(core, n, p, RESCUE_BEAM_OFF);
        }
    }
}

void rescue_core_tracker_heartbeat(rescue_core_t *core) {
    core->last_tracker_ms = get_now(core);
    core->tracker_seen = true;
}

rescue_result_t rescue_core_on_alert(rescue_core_t *core, const rescue_alert_t *alert) {
    uint32_t now = get_now(core);
    core->last_tracker_ms = now;
    core->tracker_seen = true;

    if (alert->event == RESCUE_EV_RECOVERED) {
        fifo_remove(core, alert->agv_id);
        rescue_robot_session_t *s = find_session(core, alert->agv_id);
        if (s) release_session(core, s, now, false);
        return RESCUE_OK;
    }

    /* (2) Lọc bỏ qua: sắp ra khỏi vùng (< 3 s) hoặc vị trí quá cũ (> 3 s) */
    if (alert->eta_exit_s >= 0.0f && alert->eta_exit_s < RESCUE_MIN_ETA_EXIT_S) {
        return RESCUE_IGNORED_EXITING;
    }
    if (alert->pos_age_ms > RESCUE_MAX_POS_AGE_MS) {
        return RESCUE_IGNORED_STALE_POS;
    }

    /* Đã đang được cứu thì giữ nguyên phiên hiện tại */
    if (find_session(core, alert->agv_id) != NULL) {
        return RESCUE_OK;
    }

    /* (3) Tra bảng rescue_table.h */
    uint8_t nd = 0U, bm = 0U;
    if (!rescue_lut_lookup(alert->x_m, alert->y_m, &nd, &bm)) {
        core->cnt_err_invalid_cell++;
        emit_log(core, "ERR: INVALID_CELL (rack/out-of-bounds)");
        return RESCUE_ERR_INVALID_CELL;
    }

    /* (4) & (5) Cấp phát beam / gộp / dự phòng / xếp FIFO */
    rescue_result_t res = try_assign_beam(core, alert->agv_id, nd, bm, now);
    if (res == RESCUE_QUEUED_FIFO) {
        if (!fifo_push(core, alert->agv_id, alert->x_m, alert->y_m, now)) {
            return RESCUE_ERR_QUEUE_FULL;
        }
    }
    return res;
}

void rescue_core_on_sinr(rescue_core_t *core, uint16_t agv_id, float sinr_db) {
    uint32_t now = get_now(core);
    core->last_tracker_ms = now;
    core->tracker_seen = true;

    rescue_robot_session_t *s = find_session(core, agv_id);
    if (!s) return;

    /* (7) Kiểm tra điều kiện nhả beam: SINR >= 6 dB giữ liên tục 1 s */
    if (sinr_db >= RESCUE_SINR_RELEASE_DB) {
        if (!s->above_rel_thresh) {
            s->above_rel_thresh = true;
            s->above_rel_since_ms = now;
        } else if ((uint32_t)(now - s->above_rel_since_ms) >= RESCUE_RELEASE_HOLD_MS) {
            release_session(core, s, now, false);
        }
        return;
    }
    s->above_rel_thresh = false;

    /* (6) Nếu SINR sau beam không cải thiện (< 3 dB) và chưa thử beam hạng 2 -> chuyển beam hạng 2 */
    if (sinr_db < RESCUE_SINR_MIN_OK_DB && !s->tried_beam2) {
        rescue_beam_slot_t *sl = &core->slots[s->node][s->pol];
        if (sl->robot_count == 1U) {
            uint8_t bm2 = (s->beam_idx + 1U < RESCUE_NUM_BEAMS) ? (uint8_t)(s->beam_idx + 1U) : (uint8_t)(s->beam_idx - 1U);
            if (hw_sp8t(core, s->node, s->pol, bm2) == 0) {
                s->beam_idx = bm2;
                sl->beam_idx = bm2;
                s->tried_beam2 = true;
                core->cnt_beam2_switches++;
                emit_log(core, "INFO: Switched to 2nd-choice beam");
            } else {
                core->cnt_err_sp8t++;
                emit_log(core, "ERR: SP8T_FAULT on beam2");
            }
        } else {
            s->tried_beam2 = true;
        }
    }
}

void rescue_core_tick(rescue_core_t *core) {
    uint32_t now = get_now(core);

    /* (8) Watchdog mất tracker > 5 s -> nhả hết beam, về NGHỈ */
    if (core->tracker_seen && (uint32_t)(now - core->last_tracker_ms) > RESCUE_TRACKER_TIMEOUT_MS) {
        if (rescue_core_active_beams(core) > 0U || core->fifo_count > 0U) {
            core->cnt_tracker_timeouts++;
            emit_log(core, "ERR: TRACKER_LOST (>5s) -> release all to IDLE");
            release_all_to_idle(core);
        }
        return;
    }

    /* (7) Timeout dự phòng 60 s cho từng phiên cứu sóng */
    for (uint8_t i = 0U; i < RESCUE_MAX_ACTIVE_ROBOTS; i++) {
        if (core->sessions[i].active && (uint32_t)(now - core->sessions[i].start_ms) >= RESCUE_TIMEOUT_MS) {
            release_session(core, &core->sessions[i], now, true);
        }
    }
}

uint8_t rescue_core_active_beams(const rescue_core_t *core) {
    uint8_t cnt = 0U;
    for (uint8_t n = 0U; n < RESCUE_NUM_NODES; n++) {
        for (uint8_t p = 0U; p < RESCUE_K_BEAMS_PER_NODE; p++) {
            if (core->slots[n][p].active) cnt++;
        }
    }
    return cnt;
}
