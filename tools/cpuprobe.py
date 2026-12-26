#!/usr/bin/env python3
"""Read the CPU probe of a TR-8 that runs the cpuprobe-midimon build (docs/CPUPROBE.md).

  cpuprobe.py --port hw:4,0,1 [--seconds 20] [--note "pattern playing, USB audio on"]

The probe publishes a record every 96000 audio interrupts. The tool reads each new record through
the MIDI monitor and dates it with the computer's clock: that gives the CPU clock and the real rate
of the audio interrupt. It only reads memory; it sends no note and changes nothing.
"""
import argparse, json, os, struct, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import midimon

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAGIC, VERSION = 0x50555043, 1
FIELDS = ("magic version seq calls cycles audio_sum audio_min audio_max period_min period_max "
          "idle idle_step cyccnt fm_first fm_again seq_end").split()
SIZE = 4 * len(FIELDS)


def address():
    with open(os.path.join(ROOT, "patches/cpuprobe/payload.json")) as f:
        return json.load(f)["symbols"]["cp_stat"]


def parse(data):
    """The record as a dict, or None while the probe writes it."""
    r = dict(zip(FIELDS, struct.unpack(f"<{len(FIELDS)}I", data)))
    if r["magic"] != MAGIC or r["version"] != VERSION:
        raise ValueError("no CPU probe at this address: is the cpuprobe-midimon build on the unit?")
    return r if r["seq"] == r["seq_end"] else None


def summary(records):
    """records: [(time in s, record)], in order. Needs two records with consecutive windows between
    them all; returns the figures as a dict."""
    if len(records) < 2:
        raise ValueError("not enough records")
    for (_, a), (_, b) in zip(records, records[1:]):
        if b["seq"] != a["seq"] + 1:
            raise ValueError(f"window {a['seq'] + 1} was missed: run again")
    rs = [r for _, r in records[1:]]                  # the windows that ended during the measurement
    seconds = records[-1][0] - records[0][0]
    calls, cycles = sum(r["calls"] for r in rs), sum(r["cycles"] for r in rs)
    if not cycles:
        raise ValueError("SysTick does not count on this unit: no measurement")
    audio, idle = sum(r["audio_sum"] for r in rs), sum(r["idle"] for r in rs)
    period = cycles / calls
    return {
        "seconds": seconds, "clock": cycles / seconds, "rate": calls / seconds, "period": period,
        "period_min": min(r["period_min"] for r in rs), "period_max": max(r["period_max"] for r in rs),
        "audio": audio / calls, "audio_min": min(r["audio_min"] for r in rs),
        "audio_max": max(r["audio_max"] for r in rs), "audio_share": audio / cycles,
        "idle_share": idle / cycles, "idle_low": min(r["idle"] / r["cycles"] for r in rs),
        "idle_step": rs[-1]["idle_step"],
        "cyccnt": sum(r["cyccnt"] for r in rs) / cycles,
        "fm_first": max(r["fm_first"] for r in rs), "fm_again": min(r["fm_again"] for r in rs),
        "voices": idle / calls / max(1, max(r["fm_first"] for r in rs)),
    }


def report(s):
    return "\n".join([
        f"measured for            {s['seconds']:.1f} s",
        f"CPU clock               {s['clock'] / 1e6:.2f} MHz",
        f"audio interrupt         {s['rate']:.0f} times a second, every {s['period']:.0f} cycles "
        f"({s['period_min']} to {s['period_max']})",
        f"stock audio handler     {s['audio']:.0f} cycles ({s['audio_min']} to {s['audio_max']}), "
        f"{100 * s['audio_share']:.1f} % of the CPU",
        f"idle                    {100 * s['idle_share']:.1f} % of the CPU, "
        f"{100 * s['idle_low']:.1f} % in the busiest second",
        f"one FM voice            {s['fm_first']} cycles at worst, {s['fm_again']} when run again at once",
        f"idle time, in FM voices {s['voices']:.1f} per audio interrupt (average, before any margin)",
        f"check                   idle loop turn {s['idle_step']} cycles; CYCCNT / SysTick = {s['cyccnt']:.3f}",
    ])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", required=True, help='the TR-8\'s USB port "TR-8 MIDI 2" (amidi -l)')
    ap.add_argument("--seconds", type=float, default=20)
    ap.add_argument("--note", default="", help="printed with the result: what the unit was doing")
    a = ap.parse_args()
    try:
        with midimon.Link(a.port) as link:
            midimon.ping(link)
            addr, records = address(), []
            end = time.monotonic() + a.seconds + 5
            while time.monotonic() < end:
                r = parse(midimon.read_block(link, addr, SIZE))
                now = time.monotonic()
                if r and r["seq"] and (not records or r["seq"] != records[-1][1]["seq"]):
                    records.append((now, r))
                    print(f"\rwindow {r['seq']}: idle {100 * r['idle'] / max(1, r['cycles']):.1f} %   ",
                          end="", file=sys.stderr, flush=True)
                    # the first record can be old: its date is not the end of its window
                    if len(records) == 2 and "skipped" not in locals():
                        skipped = records.pop(0)
                    elif len(records) > 1 and now - records[0][0] >= a.seconds:
                        break
                time.sleep(0.005)
            print(file=sys.stderr)
            if a.note:
                print(a.note)
            print(report(summary(records)))
    except (midimon.MidiError, ValueError) as e:
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()
