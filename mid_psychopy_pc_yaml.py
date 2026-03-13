#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
MID task (PC-only) — YAML-driven configuration.

Features
- Parameters in YAML (timings, conditions, staircase, points, blocks)
- ESC abort anywhere (clean shutdown)
- Adaptive target duration per condition (1-up/2-down), with optional
  R-Score rule: if recent hit-rate exceeds threshold, scale target duration.
- WSL-friendly window defaults (no frame-rate check, no PTB)

Run:
    python mid_psychopy_pc_yaml.py --config mid_config.yml

Requires:
    pip install psychopy pyyaml
"""

import os, csv, random, argparse
from collections import deque
from datetime import datetime

import yaml
from psychopy import visual, core, event, gui

from config_loader import load_config
from utils import timestamp, uniform_jitter, StaircaseAdaptive

import sys, os

def app_root():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))

ROOT = app_root()
os.chdir(ROOT)

# ------------------------
# Main
# ------------------------

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', default='mid_config.yml', help='Path to YAML config.')
    args = parser.parse_args()

    cfg = load_config(args.config)

    # Participant dialog
    exp_info = {"participant": "", "session": "001"}
    try:
        dlg = gui.DlgFromDict(exp_info, title="MID Task (PC)")
        if not dlg.OK:
            core.quit()
    except Exception:
        print("GUI unavailable – using defaults:", exp_info)

    # Output
    base_name = f"MID_PC_{exp_info['participant']}_{exp_info['session']}_{timestamp()}"
    out_dir = "data"
    os.makedirs(out_dir, exist_ok=True)
    csv_path = os.path.join(out_dir, base_name + ".csv")

    # Window
    win = visual.Window(
        size=cfg['win']['size'],
        fullscr=cfg['win']['fullscr'],
        color=cfg['win']['screen_color'],
        units="height",
        allowGUI=False,
        waitBlanking=cfg['win']['waitBlanking'],
        checkTiming=cfg['win']['checkTiming'],
        useFBO=cfg['win']['useFBO'],
        autoLog=False
    )
    # Ensure window presents at least one frame before first draw
    win.flip()

    # Stimuli
    fixation = visual.TextStim(win, text="+", color=cfg['win']['fixation_color'],
                               height=cfg['visuals']['text_font_height'], font=cfg['win']['font'])

    instr = visual.TextStim(
        win,
        text=("Monetary Incentive Delay (MID)\n\n"
              "Fixieren Sie die Mitte.\n"
              "Kurz darauf erscheint ein Ziel (Kreis). Drücken Sie so schnell wie möglich die Leertaste, "
              "solange das Ziel sichtbar ist.\n\n"
              "Sie können Punkte gewinnen oder Verluste vermeiden – je nach Hinweis.\n"
              "Drücken Sie eine Taste, um zu starten."),
        color=cfg['win']['text_color'], height=cfg['visuals']['text_font_height'],
        wrapWidth=1.2, font=cfg['win']['font'], alignText="center"
    )

    feedback_text = visual.TextStim(
        win, text="", color=cfg['win']['text_color'],
        height=cfg['visuals']['text_font_height'], font=cfg['win']['font']
    )

    # Points & Conditions
    points_total = cfg['points']['start']
    cond_meta = {
        c[0]: {"valence": int(c[1]), "magnitude": int(c[2]),
               "points_hit": int(c[3]), "points_miss": int(c[4])}
        for c in cfg['conditions']
    }

    # Map conditions to cue images based on magnitude
    cue_image_map = {int(k): v for k, v in cfg['visuals']['cue_images'].items()}
    cond_cue_image = {label: cue_image_map[meta["magnitude"]] for label, meta in cond_meta.items()}
    
    # Map conditions to monetary feedback images based on magnitude
    monetary_feedback_map = {int(k): v for k, v in cfg['visuals']['monetary_feedback_images'].items()}
    cond_monetary_feedback = {label: monetary_feedback_map[meta["magnitude"]] for label, meta in cond_meta.items()}

    # Load cue images
    cue_images = {}
    for label, image_path in cond_cue_image.items():
        if os.path.exists(image_path):
            cue_images[label] = visual.ImageStim(win, image=image_path, size=0.6)
        else:
            print(f"Warning: Cue image not found: {image_path}")
            # Fallback to text
            cue_images[label] = visual.TextStim(win, text="?", color=cfg['win']['text_color'], height=0.12, font=cfg['win']['font'])
    
    # Load target image
    target_image_path = cfg['visuals']['target_image']
    if os.path.exists(target_image_path):
        target_stim = visual.ImageStim(win, image=target_image_path, size=0.6)
    else:
        print(f"Warning: Target image not found: {target_image_path}")
        # Fallback to text
        target_stim = visual.TextStim(win, text="◉", color=cfg['win']['text_color'], height=0.12, font=cfg['win']['font'])
    
    # Load monetary feedback images
    monetary_feedback_images = {}
    for label, image_path in cond_monetary_feedback.items():
        if os.path.exists(image_path):
            # All images use consistent size (0.6) for visual uniformity
            monetary_feedback_images[label] = visual.ImageStim(win, image=image_path, size=0.6)
        else:
            print(f"Warning: Monetary feedback image not found: {image_path}")
            # Fallback to text
            monetary_feedback_images[label] = visual.TextStim(win, text="?", color=cfg['win']['text_color'], height=0.12, font=cfg['win']['font'])
    
    # Create monetary gain text stimuli (displayed in upper third)
    monetary_gain_text = {}
    for label, meta in cond_meta.items():
        points = meta["points_hit"]
        if points > 0:
            gain_text = f"+{points} Cent"
        else:
            gain_text = "+0 Cent"
        monetary_gain_text[label] = visual.TextStim(
            win, 
            text=gain_text, 
            color='white',      # White text for visibility
            height=0.1,         # Even larger text for better visibility
            font=cfg['win']['font'],
            pos=(0, 0.4),       # Position higher to clear the bigger image
            bold=True           # Make text bold for better visibility
        )
    
    # Load performance feedback images
    performance_feedback_images = {}
    for key, image_path in cfg['visuals']['performance_feedback_images'].items():
        if os.path.exists(image_path):
            performance_feedback_images[key] = visual.ImageStim(win, image=image_path, size=0.6)
        else:
            print(f"Warning: Performance feedback image not found: {image_path}")
            # Fallback to text
            performance_feedback_images[key] = visual.TextStim(win, text="?", color=cfg['win']['text_color'], height=0.12, font=cfg['win']['font'])

    # Staircases (per condition)
    cond_stair = {}
    for label in cond_meta.keys():
        max_ms = cfg['staircase']['per_condition_max_ms'].get(label, cfg['staircase']['max_ms'])
        cond_stair[label] = StaircaseAdaptive(
            initial_ms=cfg['staircase']['initial_ms'],
            min_ms=cfg['staircase']['min_ms'],
            max_ms=max_ms,
            step_ms=cfg['staircase']['step_ms'],
        )

    # R-Score tracking
    if cfg['rscore']['scope'] == 'per_condition':
        rscore_hist = {label: deque(maxlen=cfg['rscore']['window']) for label in cond_meta}
    else:
        rscore_hist = deque(maxlen=cfg['rscore']['window'])

    # CSV logging
    csv_headers = [
        "participant","session","timestamp","block","trial_index","condition",
        "valence","magnitude","target_ms_pre","target_ms_final","rt_ms","hit",
        "pause1_ms","pause2_ms","pause3_ms","cue_ms","feedback_ms",
        "points_change","points_total","key_pressed","rscore_scope","rscore_value",
        "trial_type"
    ]
    csv_file = open(csv_path, "w", newline="", encoding="utf-8")
    writer = csv.writer(csv_file)
    writer.writerow(csv_headers)

    # Warning stim for false early presses
    warning_stim = visual.TextStim(
        win,
        text=cfg['text'].get('too_early_warning', 'Zu früh!\nBitte warten Sie auf das Zielsymbol.'),
        color='#FF4444',
        height=cfg['visuals']['text_font_height'] * 1.5,
        font=cfg['win']['font'],
        wrapWidth=1.2,
        bold=True,
        alignText='center'
    )

    def check_escape():
        if 'escape' in event.getKeys():
            print(cfg['text']['escape_message'])
            try:
                csv_file.flush(); csv_file.close()
            except Exception:
                pass
            try:
                win.close()
            except Exception:
                pass
            core.quit()

    def make_trials(n_trials):
        labels = list(cond_meta.keys())
        n_cond = len(labels)
        base = n_trials // n_cond
        rem = n_trials % n_cond
        trials = []
        for i, lab in enumerate(labels):
            count = base + (1 if i < rem else 0)
            trials.extend([lab] * count)
        random.shuffle(trials)
        return trials

    #--------------------
    # Start + Instruction Screens
    # ------------------------

    # 1️⃣ Startscreen (Title)
    start_text = visual.TextStim(
        win,
        text=cfg['text']['title'],
        color=cfg['win']['text_color'],
        height=0.15,
        font=cfg['win']['font'],
        alignText="center"
    )
    start_sub = visual.TextStim(
        win,
        text=cfg['text']['subtitle'],
        color=cfg['win']['text_color'],
        height=cfg['visuals']['text_font_height'],
        font=cfg['win']['font'],
        pos=(0, -0.1)
    )
    start_instruction = visual.TextStim(
        win,
        text=cfg['text']['start_instruction'],
        color=cfg['win']['text_color'],
        height=cfg['visuals']['text_font_height'],
        font=cfg['win']['font'],
        pos=(0, -0.25)
    )

    # draw all start screen elements
    start_text.draw()
    start_sub.draw()
    start_instruction.draw()
    win.flip()
    core.wait(0.8)  # ensures frame appears before waiting
    event.clearEvents()
    keys = event.waitKeys(keyList=cfg['task']['resp_keys'] + ['escape'])
    if 'escape' in keys:
        check_escape()

    # 2️⃣ Kurzanleitung
    instruction_text = visual.TextStim(
        win,
        text=cfg['text']['task_instructions'],
        color=cfg['win']['text_color'],
        height=cfg['visuals']['text_font_height'],
        wrapWidth=1.2,
        font=cfg['win']['font'],
        alignText="center"
    )
    instruction_text.draw()
    win.flip()
    keys = event.waitKeys(keyList=cfg['task']['resp_keys'] + ['escape'])
    if 'escape' in keys:
        check_escape()


    # Practice (optional)
    def run_trial(trial_idx, block_idx, cond_label):
        nonlocal points_total
        meta = cond_meta[cond_label]
        stair = cond_stair[cond_label]
        fp_enabled = cfg.get('false_press', {}).get('enabled', True)
        fp_warning_sec = cfg.get('false_press', {}).get('warning_ms', 1500) / 1000.0
        resp_keys = cfg['task']['resp_keys']

        while True:
            # Timing from config — re-jittered on each retry attempt
            cue_ms = int(cfg['timings']['cue_ms'])
            p1_lo, p1_hi = cfg['timings']['pause1_ms_range']
            p2_lo, p2_hi = cfg['timings']['pause2_ms_range']
            p3_lo, p3_hi = cfg['timings']['pause3_ms_range']
            fb_ms = int(cfg['timings']['feedback_ms'])

            pause1_ms = int(uniform_jitter(p1_lo, p1_hi))
            pause2_ms = int(uniform_jitter(p2_lo, p2_hi))
            pause3_ms = int(uniform_jitter(p3_lo, p3_hi))

            # Target duration from staircase
            target_ms_pre = stair.get_ms()

            # R-Score rule
            rscore_value = ''
            if cfg['rscore']['enabled']:
                if isinstance(rscore_hist, dict):  # per_condition
                    hist = rscore_hist[cond_label]
                    if len(hist) > 0:
                        r = 100.0 * (sum(hist) / len(hist))
                        rscore_value = f"{r:.1f}"
                        if r > cfg['rscore']['threshold']:
                            target_ms = max(cfg['staircase']['min_ms'], int(target_ms_pre * cfg['rscore']['scale']))
                        else:
                            target_ms = target_ms_pre
                    else:
                        target_ms = target_ms_pre
                else:  # global
                    if len(rscore_hist) > 0:
                        r = 100.0 * (sum(rscore_hist) / len(rscore_hist))
                        rscore_value = f"{r:.1f}"
                        if r > cfg['rscore']['threshold']:
                            target_ms = max(cfg['staircase']['min_ms'], int(target_ms_pre * cfg['rscore']['scale']))
                        else:
                            target_ms = target_ms_pre
                    else:
                        target_ms = target_ms_pre
            else:
                target_ms = target_ms_pre

            # Respect per-condition max and global max
            per_max = cfg['staircase']['per_condition_max_ms'].get(cond_label, None)
            max_cap = per_max if per_max is not None else cfg['staircase']['max_ms']
            target_ms = min(target_ms, max_cap)

            # Helper: poll for false press during a phase; returns (detected, rt_ms, key)
            def _wait_guarded(draw_fn, duration_sec):
                draw_fn()
                event.clearEvents()
                fp_clock = core.Clock()
                while fp_clock.getTime() < duration_sec:
                    keys = event.getKeys(keyList=['escape'] + resp_keys)
                    for k in keys:
                        if k == 'escape':
                            check_escape()
                        else:
                            return True, int(fp_clock.getTime() * 1000), k
                    core.wait(0.0001)
                return False, None, None

            def _log_fp(trial_type, fp_rt, fp_key):
                writer.writerow([
                    exp_info["participant"], exp_info["session"], timestamp(),
                    block_idx, trial_idx, cond_label,
                    meta["valence"], meta["magnitude"], target_ms_pre, target_ms,
                    fp_rt, 0,
                    pause1_ms, pause2_ms, pause3_ms, cue_ms, fb_ms,
                    0, points_total, fp_key,
                    cfg['rscore']['scope'], rscore_value,
                    trial_type
                ])

            # Phase 1: ITI/pause1 — guarded for false early presses
            fp_detected, fp_rt, fp_key = _wait_guarded(
                lambda: (fixation.draw(), win.flip()),
                pause1_ms / 1000.0
            )
            if fp_enabled and fp_detected:
                _log_fp('false_press_pause1', fp_rt, fp_key)
                warning_stim.draw(); win.flip()
                core.wait(fp_warning_sec); check_escape()
                continue

            # Phase 2: Cue — guarded for false early presses
            fp_detected, fp_rt, fp_key = _wait_guarded(
                lambda: (cue_images[cond_label].draw(), win.flip()),
                cue_ms / 1000.0
            )
            if fp_enabled and fp_detected:
                _log_fp('false_press_cue', fp_rt, fp_key)
                warning_stim.draw(); win.flip()
                core.wait(fp_warning_sec); check_escape()
                continue

            # Phase 3: Anticipation/pause2 — guarded for false early presses
            fp_detected, fp_rt, fp_key = _wait_guarded(
                lambda: (fixation.draw(), win.flip()),
                pause2_ms / 1000.0
            )
            if fp_enabled and fp_detected:
                _log_fp('false_press_pause2', fp_rt, fp_key)
                warning_stim.draw(); win.flip()
                core.wait(fp_warning_sec); check_escape()
                continue

            # Phase 4: Target + response
            event.clearEvents()
            rt = None; keyname = None
            clock = core.Clock()
            target_stim.draw(); win.flip()
            tgt_sec = target_ms / 1000.0

            while clock.getTime() < tgt_sec:
                all_keys = event.getKeys()
                if all_keys:
                    for key in all_keys:
                        if key == 'escape':
                            check_escape()
                        elif key == 'space' or key in cfg['task']['resp_keys']:
                            keyname = key
                            rt = int(clock.getTime() * 1000.0)
                            break
                    if rt is not None:
                        break
                core.wait(0.0001)

            # Target off
            fixation.draw(); win.flip()

            # Hit criterion
            hit = (rt is not None and rt <= target_ms)

            # Feedback
            delta_points = meta["points_hit"] if hit else meta["points_miss"]
            points_total += delta_points
            stair.update(hit)

            # Show performance feedback image
            perf_key = "hit" if hit else "miss"
            performance_feedback_images[perf_key].draw(); win.flip(); core.wait(fb_ms / 1000.0); check_escape()

            # Show monetary feedback image
            if not hit:
                monetary_feedback_images["NEUTRAL"].draw()
                monetary_gain_text["NEUTRAL"].draw()
                win.flip(); core.wait(fb_ms / 1000.0); check_escape()
            else:
                monetary_feedback_images[cond_label].draw()
                monetary_gain_text[cond_label].draw()
                win.flip(); core.wait(fb_ms / 1000.0); check_escape()

            # Pause3 (post-feedback)
            fixation.draw(); win.flip(); core.wait(pause3_ms / 1000.0); check_escape()

            # Update R-Score history
            if isinstance(rscore_hist, dict):
                rscore_hist[cond_label].append(1 if hit else 0)
            else:
                rscore_hist.append(1 if hit else 0)

            # Log valid trial
            writer.writerow([
                exp_info["participant"], exp_info["session"], timestamp(), block_idx, trial_idx, cond_label,
                meta["valence"], meta["magnitude"], target_ms_pre, target_ms,
                rt if rt is not None else "", int(hit),
                pause1_ms, pause2_ms, pause3_ms, cue_ms, fb_ms,
                delta_points, points_total, keyname or "",
                cfg['rscore']['scope'], rscore_value,
                'valid'
            ])
            break

    # Practice
    if cfg['task']['practice_trials'] > 0:
        labels = [c[0] for c in cfg['conditions']]
        # balance practice trials
        n = cfg['task']['practice_trials']
        per = max(1, n // len(labels))
        prac_trials = []
        for lab in labels:
            prac_trials += [lab] * per
        random.shuffle(prac_trials)
        for ti, cond in enumerate(prac_trials, start=1):
            run_trial(ti, block_idx=0, cond_label=cond)
        txt = visual.TextStim(win, text=cfg['text']['practice_end'],
                              color=cfg['win']['text_color'], height=cfg['visuals']['text_font_height'], font=cfg['win']['font'])
        txt.draw(); win.flip()
        keys = event.waitKeys(keyList=cfg['task']['resp_keys'] + ['escape'])
        if 'escape' in keys:
            check_escape()

    # Main blocks
    for b in range(1, cfg['task']['n_blocks'] + 1):
        blk = visual.TextStim(win, text=cfg['text']['block_start'].format(block_num=b, total_blocks=cfg['task']['n_blocks']),
                              color=cfg['win']['text_color'], height=cfg['visuals']['text_font_height'], font=cfg['win']['font'])
        blk.draw(); win.flip()
        keys = event.waitKeys(keyList=cfg['task']['resp_keys'] + ['escape'])
        if 'escape' in keys:
            check_escape()

        trials = []
        # balanced distribution per block
        labels = [c[0] for c in cfg['conditions']]
        base = cfg['task']['trials_per_block'] // len(labels)
        rem = cfg['task']['trials_per_block'] % len(labels)
        for i, lab in enumerate(labels):
            count = base + (1 if i < rem else 0)
            trials.extend([lab] * count)
        random.shuffle(trials)

        for ti, cond in enumerate(trials, start=1):
            run_trial(ti, block_idx=b, cond_label=cond)

    # Goodbye
    end_text = visual.TextStim(win, text=cfg['text']['experiment_end'].format(total_points=points_total),
                               color=cfg['win']['text_color'], height=cfg['visuals']['text_font_height'], font=cfg['win']['font'])
    end_text.draw(); win.flip(); core.wait(2.0)

    try:
        csv_file.flush(); csv_file.close()
    except Exception:
        pass
    win.close(); core.quit()

if __name__ == "__main__":
    main()
