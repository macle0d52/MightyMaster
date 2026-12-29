"""Mighty Plug Pro / Space to Air V2 conversion. No MIDI or library writes.

Field reference: tuntorius/mightier_amp e05b6d0, PlugProPreset, NuxConstants,
plug_pro and plug_air effect definitions. Model matches are hypotheses about tone.
"""
import base64

from air import PREFIX, unpack, decode, AMPS as AIR_AMPS, CABS as AIR_CABS


# Pro model IDs to Air V2 IDs. No guessed cabinet or amplifier replacements.
AMPS = {1:0, 2:1, 5:2, 9:3, 12:4, 13:5, 15:6, 16:7, 17:8, 26:9, 27:11, 29:12}
CABS = {1:5, 2:3, 3:6, 7:4, 17:2, 18:1, 25:8, 28:9, 31:10, 32:12, 33:13, 34:14}
# Target model, then source payload offsets in Air control order.
PEDALS = {4:(12,20,21,22), 5:(5,22,21,20), 7:(11,20,22,21),
          9:(10,20,21,22), 10:(9,20,21,22), 11:(8,20,21,22),
          12:(6,20,21), 13:(4,20,21,22)}
MOD = {1:(1,54,55,56), 3:(2,56,55,54), 8:(0,54,55), 11:(5,54,55)}
DELAY = {2:(1,63,62,61), 5:(3,61,62,63)}
REVERB = {1:(0,70,72,71), 3:(2,70,71), 4:(3,70,71)}
# Additional models for the interactive path only. Missing controls need a warning.
REVIEW_MOD = {**MOD, 9:(3,54,55,57)}
REVIEW_REVERB = {**REVERB, 2:(1,70,73)}
ORDER = (5,1,2,3,9,4,6,7,8)
SLOTS = ("", "COMP", "EFX", "AMP", "EQ", "GATE", "MOD", "DLY", "RVB", "IR")
NAMES = {
    1: "Rose Comp|K Comp|Studio Comp",
    2: "Distortion+|RC Boost|AC Boost|Dist One|T Screamer|Blues Drive|Morning Drive|Eat Dist|Red Dirt|Crunch|Muff Fuzz|Katana|ST Singer|Touch Wah",
    3: "Jazz Clean|Deluxe Rvb|Bass Mate|Tweedy|Twin Reverb|Hiwire|Cali Crunch|Class A15|Class A30|Plexi 100|Plexi 45|Brit 800|1987x50|Slo 100|Fireman HBE|Dual Rect|DIE VH4|Vibro King|Budda|Mr. Z38|Super Rvb|Brit Blues|Match D30|Brit 2000|Uber HiGain|AGL|MLD|Optima Air|Stageman",
    4: "6-band EQ|EQ 2|10-band EQ",
    5: "Noise Gate",
    6: "CE-1|CE-2|ST Chorus|Vibrato|Detune|Flanger|Phase 90|PH 100|SCF|U-Vibe|Tremolo|Rotary|SCH-1|Mono Octave",
    7: "Analog|Digital Delay|Mod Delay|Tape Echo|Pan Delay|Phi Delay",
    8: "Room|Hall|Plate|Spring|Shimmer|Damp",
    9: "JZ120|DR112|TR212|HIWIRE412|CALI 112|A112|GB412|M1960AX|M1960AV|M1960TV|SLO412|FIREMAN 412|RECT 412|DIE412|MATCH212|UBER412|BS410|A212|M1960AHW|M1936|BUDDA112|Z212|SUPERVERB410|VIBROKING310|AGL_DB810|AMP_SV212|AMP_SV410|AMP_SV810|BASSGUY410|EDEN410|MKB410|G-HBIRD|G-J15|M-D45",
}


# Listening hypotheses only. Keys use the Pro names above, values use Air names.
# Never merge these with AMPS or CABS, which drive direct conversion.
AMP_TRIALS = {
    "Plexi 100": ("1987 X 50", "Same Plexi family, different power and breakup."),
    "Plexi 45": ("1987 X 50", "Try this for vintage British crunch. The attack may be sharper."),
    "Brit 2000": ("Brit 800", "Try British crunch with less modern gain."),
    "Slo 100": ("Fireman HBE", "Try this for sustained high gain. The midrange may change."),
    "Uber HiGain": ("Dual Rect", "Try this for heavy lows and saturated rhythm."),
    "Super Rvb": ("Twin Rvb", "Try a wide clean sound. Breakup may come later."),
    "Vibro King": ("Deluxe Rvb", "Try this for clean tones near breakup."),
    "Tweedy": ("Deluxe Rvb", "Try a smaller combo sound with a different breakup."),
    "Bass Mate": ("Deluxe Rvb", "Loose match for vintage guitar tones. Check low notes."),
    "Hiwire": ("Twin Rvb", "Prioritizes clean headroom over British voicing."),
    "Mr. Z38": ("Class A30", "Try this for bright, responsive chord attack."),
    "Match D30": ("Class A30", "Try this for chime and edge of breakup."),
    "Optima Air": ("Stageman", "Acoustic starting point. Check the body resonance."),
}
CAB_TRIALS = {
    "M1960AV": ("1960A", "Same cabinet family. Speaker voicing may differ."),
    "M1960TV": ("GB412", "Try a warmer vintage 4×12 sound."),
    "HIWIRE412": ("1960A", "Try a British 4×12 with a clear attack."),
    "SUPERVERB410": ("BS410", "Keeps a 4×10 layout. Check the low mids."),
    "VIBROKING310": ("BS410", "Keeps 10-inch speakers, with four instead of three."),
    "A112": ("A212", "Similar combo family, with two speakers instead of one."),
    "Z212": ("A212", "Try a bright 2×12 for open chords."),
    "MATCH212": ("A212", "Try a chiming 2×12 for open chords."),
    **{name: ("V412", "Try a focused 4×12 for high gain. Check treble and bass.")
       for name in ("RECT 412", "DIE412", "SLO412", "FIREMAN 412", "UBER412")},
}


def source_name(block, code):
    index = code & 63
    if block == 9 and index > 34:
        return f"User IR {index-34}"
    return NAMES[block].split("|")[index-1]


def inspect_pro(qr):
    if not isinstance(qr,str) or not qr.startswith(PREFIX):
        raise ValueError("Expected a Mighty Amp URI")
    data = base64.b64decode(qr[len(PREFIX):], validate=True)
    if len(data) != 115 or data[:2] != bytes((15,1)):
        raise ValueError("Expected a 115-byte Pro/Space 15/1 preset")
    p = data[2:]
    if sorted(p[89:98]) != list(range(1,10)):
        raise ValueError("Unsupported signal order encoding")
    if any(p[i] & 128 or not 1 <= (p[i] & 63) <= limit
           for i,limit in enumerate((3,14,29,3,1,14,6,6,54),1)):
        raise ValueError("Unknown block ID")
    # Signal Vault exports carry a 15-byte ASCII label after the routing table.
    # Accept blank or zero-padded labels, never arbitrary binary extensions.
    if any(not 32 <= byte <= 126 for byte in p[98:].rstrip(b"\0")):
        raise ValueError("Unsupported preset label encoding")
    if any(p[10:14]+p[:1]+p[81:84]+p[85:89]) or max(p[14:81]) > 100 or p[84]>100:
        raise ValueError("Unexpected extension or parameter range")
    active = [i for i in p[89:98] if not p[i] & 64]
    issues = []
    if active != [i for i in ORDER if i in active]:
        issues.append("Active block order")
    if 1 in active and 2 in active:
        issues.append("COMP and EFX need one slot")
    if 4 in active:
        issues.append("Independent EQ")
    for block,mapping in ((1,{1}), (2,PEDALS), (3,AMPS), (6,MOD), (7,DELAY), (8,REVERB), (9,CABS)):
        if block in (3,9) and block not in active:
            issues.append(SLOTS[block]+" bypass")
        elif block in active and p[block] not in mapping:
            issues.append("User IR" if block==9 and p[9]>=35 else f"{SLOTS[block]} model {p[block]}")
    if 9 in active:
        if p[79:81] != bytes((0,100)):
            issues.append("IR cuts")
        if not 25 <= p[78] <= 75:
            issues.append("IR gain outside ±6 dB")
    if (p[3] in (1,5) and p[32]>1) or (p[2]==12 and p[20]>1):
        issues.append("Unknown switch value")
    return p,active,issues


def convert_pro(qr):
    """Build an experimental Air draft only if every active block has a mapping."""
    p,active,issues = inspect_pro(qr)
    if issues:
        raise ValueError(", ".join(issues))
    return _pack_air(p, active, AMPS[p[3]], CABS[p[9]])


def _pack_air(p, active, amp, cab):
    d = bytearray(42)
    d[:2] = bytes((11,2))
    # Inactive blocks stay bypassed. Their latent settings are not transferable.
    d[2:5] = bytes((127 if 5 in active else 0,p[49],p[50]))
    d[10] = d[18] = 127
    d[11] = amp
    if p[3] in AMPS:
        d[12:18] = p[27:33]
        if p[3] in (1,5):
            d[17] *= 127
    else:
        d[12:18] = bytes((64 if amp==10 else 50,20,50,50,50,0 if amp in (0,2) else 50))
    d[19] = cab
    d[20] = max(0,min(100,2*p[78]-50)) if 9 in active else 50
    for block,start,mapping in ((1,5,{1:(13,16,15)}),(2,5,PEDALS),(6,21,REVIEW_MOD),
                                (7,26,DELAY),(8,31,REVIEW_REVERB)):
        if block not in active:
            continue
        model,*offsets = mapping[p[block]]
        d[start:start+2] = bytes((127,model))
        d[start+2:start+2+len(offsets)] = bytes(p[i] for i in offsets)
    if 2 in active and p[2]==12:
        d[7] *= 127
    if p[8]==2:
        d[35] = 50  # Liveliness does not directly map to damping.
    # Digital/Pan time scales coincide up to 75%, then end at 990 vs 1197 ms.
    if 7 in active and d[28]>75:
        d[28] = 75 + round((d[28]-75)*(990.229-739.841)/(1197.279-739.841))
    result = PREFIX + base64.b64encode(d).decode("ascii")
    unpack(result)
    return result


def conversion_plan(qr, choices=None):
    """Preview losses and require user choices for missing always-on blocks."""
    p,active,issues = inspect_pro(qr)
    if "Unknown switch value" in issues:
        raise ValueError("Unsupported switch encoding. Original preset kept.")
    if choices is None:
        choices = {}
    if not isinstance(choices,dict):
        raise ValueError("Invalid replacement selection.")
    names = {i:source_name(i,p[i]) for i in ORDER}
    warnings, required, suggestions = [], {}, {}
    mapped = {}
    for i,key,models,targets in ((3,"amp",AMPS,AIR_AMPS),(9,"cab",CABS,AIR_CABS)):
        if p[i] in models:
            mapped[i] = models[p[i]]
            continue
        reason = "bypassed" if i not in active else "no direct match"
        required[key] = f"{SLOTS[i]} · {names[i]} ({reason})"
        trial = (AMP_TRIALS if i == 3 else CAB_TRIALS).get(names[i])
        if i in active and trial:
            name, note = trial
            suggestions[key] = dict(index=targets.index(name), name=name, note=note)
        elif i == 9 and i not in active:
            warnings.append("The source cabinet is off. Choose a cabinet by ear.")
        elif i == 9 and p[i] >= 35:
            warnings.append("A user IR number does not identify its sound. Choose a cabinet by ear.")
        if key in choices:
            if type(choices[key]) is not int or not 0 <= choices[key] < len(targets):
                raise ValueError("Invalid replacement model.")
            mapped[i] = choices[key]
        warnings.append("Air requires an amp. Replacement uses neutral controls and Level 20."
                        if i==3 else "Air requires a cabinet. The original IR cannot be reproduced.")
    if choices.keys()-required.keys():
        raise ValueError("Unexpected replacement.")
    if p[8]==2:
        warnings.append("Hall retains Decay and Mix. Pre Delay and Liveliness are omitted. Damp starts at 50.")
    if p[6]==9:
        warnings.append("SCF retains Speed, Width and Intensity. Mode is omitted.")
    kept = set(active)
    for i,models in ((1,{1}),(2,PEDALS),(4,{}),(6,REVIEW_MOD),(7,DELAY),(8,REVIEW_REVERB)):
        if i in active and p[i] not in models:
            kept.remove(i)
            reason = "Air has no separate EQ block." if i==4 else "No verified mapping."
            warnings.append(f"{SLOTS[i]} · {names[i]} omitted. {reason}")
    if {1,2} <= kept:
        kept.remove(1)
        warnings.append(f"{names[1]} omitted. The single Air EFX slot keeps {names[2]}.")
    if [i for i in active if i in kept] != [i for i in ORDER if i in kept]:
        warnings.append("Active effects move to Air’s fixed signal order.")
    if 9 in active and p[79:81] != bytes((0,100)):
        warnings.append("Cabinet low and high cuts omitted.")
    if 9 in active and not 25<=p[78]<=75:
        warnings.append("Cabinet gain limited to the Air range of ±6 dB.")
    if 5 in kept:
        warnings.append("Gate sensitivity and decay approximate Threshold and Sustain.")
    if 6 in kept and p[6]==3:
        warnings.append("ST Chorus width and intensity approximate Depth and Mix.")
    plan = dict(source=qr, required=required, suggestions=suggestions, warnings=warnings,
                chain=[names[i] for i in active])
    if len(mapped)==2:
        result = _pack_air(p,kept,mapped[3],mapped[9])
        plan.update(qr=result, level=unpack(result)[13],
                    target=[b["model"] for b in decode(result) if b["on"]])
    return plan
