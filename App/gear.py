"""Read-only listening guide, keyed by Plug/Air V2 model order (see air.py)."""

# Reference confidence, instrument or device, character, use, pairing and listening test.
# R: same name in the unofficial Plug Pro reference. F: family analogy. T: technique.
ROWS = """
R|BOSS NF-1 style|Cuts idle hiss between notes. A high threshold can shorten quiet tails.|Stops in high-gain riffs|Dual Rect + V412|Raise Threshold during a rest, then let a fretted note fade. Back off if it disappears abruptly.
T|Envelope filter / auto-wah|Pick strength sweeps a resonant vowel sound.|Funk and syncopated single notes|Jazz Clean + JZ120|Alternate muted and accented notes. Set Sense so only the accents open the sweep fully.
F|Shin-ei Uni-Vibe family|An uneven, swaying pulse before the amp.|Psychedelic leads|1987 X 50 + GB412|Compare with the MOD version. Putting the motion before distortion changes how the peaks break up.
T|Amplitude tremolo|Cycles the loudness without moving pitch.|Surf and slow chords|Deluxe Rvb + Spring|Play a sustained chord and align the pulse with eighth notes.
F|MXR Phase 100|Sweeping notches give the pick attack a hollow edge.|Funk and vintage rock|Brit 800 + 1960A|Keep the sweep slow. Compare with PH 100 in MOD to hear the effect after the amp.
R|Vertex Steel String style|Adds a little grit and presence without hiding the pick.|Blues and edge of breakup|Deluxe Rvb + DR112|Keep Gain low. Turn Filter while switching from the neck pickup to the bridge.
R|Ibanez Tube Screamer TS9|A midrange push and leaner lows tighten palm mutes.|Metal rhythm and blues leads|Dual Rect + V412|Start with Drive near minimum and raise Level gently. Compare low-string definition at matched loudness.
R|Keeley Katana Boost|Pushes the amp input while retaining the basic pickup tone.|Clean boost and lead lift|Class A30 + A212|Start with Boost off and Volume low. Listen for the first extra hair on a hard attack.
T|Three-band equalizer|Shapes the signal before it reaches the amp.|Taming boom or emphasizing mids|Twin Rvb + TR212|Try cutting Bass instead of adding Treble. The lows will drive the amp less.
R|Electro-Harmonix Big Muff Pi|Long, compressed fuzz with a broad wall of harmonics.|Sustained leads and alternative rock|Twin Rvb + Digital|Start with a clean amp. Reduce Sustain until bends remain distinct.
F|MI Audio Crunch Box style|Dense British-style crunch with an aggressive upper midrange.|Hard rock power chords|Jazz Clean + GB412|Get the distortion from the pedal first. Add amp gain only if the attack still feels thin.
F|Red Dirt overdrive family|A gritty drive that brings the middle strings forward.|Blues rock and solo lines|Deluxe Rvb + Room|Compare directly with T Screamer at similar loudness. Listen for how softly picked notes clean up.
R|JHS Morning Glory style|Light breakup that follows picking dynamics.|Indie rhythm and open chords|Class A30 + A212|Keep Drive modest. Listen for the low strings staying clear as the top strings ring.
R|BOSS DS-1 Distortion|Grainy distortion with a cutting top end.|Punk and grunge|Brit 800 + GB412|Roll Tone back before adding more gain. Test two-note chords for definition.
R|Ross Compressor|Evens out peaks and brings up quieter notes.|Clean funk and fingerpicking|Jazz Clean + CE-1|Match bypass loudness with Level. Lower Sustain if string noise starts to dominate.
R|Roland JC-120 Jazz Chorus|Fast, glassy cleans with very little grit.|Jazz, funk and clean arpeggios|JZ120 + CE-1|Start with Bright off. Add a little chorus and check whether close chord voices remain separate.
R|Fender Deluxe Reverb|Rounded cleans turn grainy as the input gets hotter.|Blues and roots rock|DR112 + Spring|Set Gain so a gentle chord stays clean and a firm downstroke breaks up.
R|Fender Twin Reverb|A broad, clear clean foundation with firm lows.|Pedal platforms and surf|TR212 + Spring|Compare the neck and bridge pickups before enabling Bright. Try Muff Fuzz for long leads.
R|Vox AC30|Chiming upper mids and a lively, rough edge.|British pop and layered chords|A212 + Morning Drive|Use Cut to smooth hard attacks. Listen to the high strings of an open chord.
R|Marshall JCM800|A forward midrange and a punchy crunch.|Hard rock and classic metal|1960A + T Screamer|Keep Bass restrained and use Middle to bring rhythm guitar through a backing track.
R|Marshall 1987X Plexi|Open, percussive crunch that reacts to guitar volume.|Classic rock riffs|GB412 + Katana|Roll the guitar volume down, then bring it back up. Listen for how quickly the grit returns.
R|Friedman BE-100 HBE style|Thick British-style gain with a smooth lead sustain.|Modern hard rock|GB412 + Digital|Try less Gain than expected. Add a short delay for a lead without blurring the attack.
R|Mesa/Boogie Dual Rectifier|Deep lows, a coarse top and a wide high-gain sound.|Metal and heavy rhythm|T Screamer + V412|Play tight palm mutes. Reduce Bass before increasing Presence, then compare with a low-drive boost.
R|Diezel VH4|Focused high gain with a sharp stop between notes.|Precise riffs and industrial metal|V412 + Noise Gate|Start with moderate Gain and play alternating open and muted notes. Add gate only as needed.
R|Aguilar Tone Hammer|Rounded bass with weight in the low mids.|Fingerstyle bass|AGL_DB810 + Rose Comp|Move MidFreq while cutting Middle slightly to locate a boxy resonance.
F|Bass preamp with contour|Contour changes the balance between fundamental and attack.|Vintage and modern bass|AMP_SV810 + Room|Match loudness across the contour settings before judging the bass response.
R|NUX NBP-5 Melvin Lee Davis|Defined bass transients and adjustable mid focus.|Articulate bass and slap|MKB_410 + Rose Comp|Boost Middle a little and sweep MidFreq to find string definition.
R|NUX Stageman|A relatively neutral starting point for acoustic profiles.|Fingerstyle and acoustic strumming|M D45 + Hall|Keep Gain low. Choose the body profile before compensating with EQ.
F|Marshall 1960A 4×12|A punchy stack sound with clear upper mids.|British crunch|Brit 800 + Room|Compare with GB412 using the same riff and matched levels.
R|Vox AC30 2×12|Open, bright chords with less low-end weight.|Jangle and indie rock|Class A30 + CE-1|Compare open chords with the bridge pickup, then soften the amp top if needed.
R|Fender Bassman 4×10|Broad mids with a brisk low-string response.|Blues and vintage bass|Deluxe Rvb + Spring|Try short walking lines and compare their attack with DR112.
F|Fender Deluxe Reverb 1×12|A compact, focused sound with a woody edge.|Blues and country|Deluxe Rvb + Rose Comp|Play double stops and compare the middle strings with TR212.
F|Greenback-style 4×12|Warm mids and a softer top than a bright modern stack.|Classic rock|1987 X 50 + Room|Try this after a bright pedal before cutting Treble at the amp.
F|Roland JC-120 2×12|Clean highs and clear separation between notes.|Chorus and clean comping|Jazz Clean + ST Chorus|Use a clean chord with added ninths to judge separation.
F|Fender Twin Reverb 2×12|Wide lows and a clear, bright attack.|Surf and clean pedal tones|Twin Rvb + Spring|Turn off reverb first to hear the cabinet contribution.
F|Vintage-style 4×12|A focused upper-mid bite that helps dense riffs cut through.|Heavy rhythm|Dual Rect + T Screamer|Compare with GB412 on the same palm-muted riff. Reduce Presence if the pick sounds brittle.
R|Aguilar DB 810|Full bass with a broad low-mid push.|Rock bass|AGL + Rose Comp|Play sustained low notes and compare definition with AMP_SV810.
R|Ampeg SVT-810|Firm, concentrated bass with a pronounced attack.|Driven rock bass|Starlift + Noise Gate|Try a pick and compare muted notes with AGL_DB810.
F|Bass 4×10 cabinet|Quick lows and a clear upper register.|Slap and syncopated bass|MLD + Rose Comp|Listen to the balance between thumb hits and popped notes.
F|Trace Elliot-style 4×10|A bright bass cabinet character with a crisp edge.|Pick bass and funk|AGL + Room|Start without a treble boost and compare attack with MKB_410.
R|Gibson Hummingbird|A rounded acoustic body with a woody middle.|Strummed pop|Stageman + Room|Try the neck pickup with a light touch. Compare body resonance with G J45.
R|Gibson J-15|A compact acoustic impression with a dry attack.|Fingerpicked accompaniment|Stageman + Plate|Listen to alternating bass notes before adding ambience.
R|Martin D-45|A broad dreadnought response with shimmering chords.|Open-chord accompaniment|Stageman + Hall|Try lighter strumming and compare low-string bloom with M HD28.
F|Gibson J-200|A big, resonant acoustic sound with a strong bass foundation.|Full strumming|Stageman + Room|Reduce Bass if fast downstrokes build up too much weight.
F|Gibson J-45|A warm, dry middle that suits individual notes.|Roots and folk|Stageman + Rose Comp|Compare a picked melody with G HBird before adding compression.
F|Taylor 314 family|A bright acoustic profile with distinct upper strings.|Fingerstyle and clean arpeggios|Stageman + Plate|Keep Treble neutral first and listen for finger noise.
F|Martin HD-28|A deep acoustic body with a strong low end.|Flatpicking|Stageman + Room|Alternate bass runs and open chords. Trim the low end if the runs blur.
F|MXR Phase 100|A moving, hollow notch after the amp.|Funk and psychedelic rhythm|1987 X 50 + GB412|Compare against the EFX phaser at similar speed to hear the difference in chain position.
R|BOSS CE-1 Chorus Ensemble|Warm pitch movement with a soft, doubled texture.|Clean chords and ballads|Jazz Clean + JZ120|Set a slow rate and increase depth until the chord starts to shimmer.
R|MXR M134 Stereo Chorus|Broad, glossy doubling with an adjustable blend.|Wide clean arpeggios|Twin Rvb + TR212|Start with a low Mix. Compare headphones with the built-in speakers.
R|TC Electronic Stereo Chorus +|A smooth, polished modulation with a broad sweep.|Clean pop and ambient guitar|Jazz Clean + Plate|Keep Speed low and widen the sweep gradually.
F|Uni-Vibe family|A liquid, uneven wobble after distortion.|Psychedelic leads|1987 X 50 + Analog|Compare Vibe and Chorus on a held bend. Keep depth modest with delay.
T|Amplitude tremolo|Rhythmic volume changes after the amp.|Surf and cinematic clean parts|Deluxe Rvb + Spring|Match the pulse to the beat, then raise Depth until the gaps become distinct.
R|BOSS DM-2 style|Darker repeats fall behind the dry note.|Slapback and warm solos|Deluxe Rvb + Spring|Start with one quiet repeat. Increase Time until the echo separates from the pick.
R|BOSS DD-2 style|Clear repeats keep the edges of each note.|Rhythmic picking and lead|Fireman HBE + Plate|Use a short phrase with a rest. Keep Repeat low so the next phrase has space.
R|Ibanez DML10 style|A gentle pitch movement colors the echoes.|Ambient and spacious clean tones|Jazz Clean + Hall|Use a modest Mix and hold a chord to hear the moving tails.
T|Stereo ping-pong delay|Alternating echoes move between left and right.|Stereo leads and soundscapes|Class A30 + Room|Use headphones to judge the stereo motion. Start with quiet repeats.
T|Room reflections|Short reflections add a sense of distance.|Tight rhythm and natural cleans|Brit 800 + 1960A|Reduce Mix until the space is most noticeable when bypassed.
T|Concert hall reflections|Long, diffuse tails fill gaps between phrases.|Ambient and slow leads|Jazz Clean + Mod Delay|Leave space between chords and shorten Decay when the harmony becomes cloudy.
T|Plate reverb|A smooth, dense tail adds sheen without a strong room impression.|Lead guitar and ballads|Twin Rvb + Digital|Try a low Mix to keep the pick attack close.
T|Spring reverb|A metallic splash follows sharp attacks.|Surf and vintage blues|Deluxe Rvb + Tremolo|Play muted low notes and listen for the springy splash after each attack.
""".strip().splitlines()



HISTORY = {
    "Dual Rect": ("USA · 1990s · High gain", "https://www.guitarworld.com/features/how-the-mesa-boogie-dual-rectifier-defined-90s-rock-guitar"),
    "Jazz Clean": ("Japan · 1975 · Solid state", "https://www.roland.com/us/products/JC-120/"),
    "Brit 800": ("UK · 1981 · Tube amp", "https://www.marshall.com/us/en/backstage/history-of/the-amps-that-changed-music-jcm800"),
    "DIE VH4": ("Germany · 1990s · High gain", "https://www.diezelamplification.com/vh4/"),
    "Dist One": ("Japan · 1978 · Distortion", "https://www.boss.info/global/products/ds-1/"),
}
CONTROL = {
    "Threshold":"Sets how strong a note must be to open the gate.",
    "Sustain":"Extends the tail. Too much can bring up background noise.",
    "Type":"Selects the wah voicing. Try Cry, VX, Full and Talk with the same picking force.",
    "Wow":"Adjusts how pronounced the filter sweep sounds.",
    "Sense":"Sets how readily the filter reacts to your pick.",
    "Rate":"Sets the speed of each cycle.",
    "Depth":"Sets how far the sound moves during a cycle.",
    "Mode":"Selects Vibe or Chorus for a different balance of motion and doubling.",
    "Intensity":"Changes how strongly the sweep colors each note.",
    "Volume":"Controls the pedal output hitting the next stage.",
    "Gain":"Raises input drive. Higher settings add compression and breakup.",
    "Filter":"Changes the brightness of the driven signal.",
    "Level":"Sets pedal output. A higher setting can drive the amp harder.",
    "Tone":"Balances darker body against brighter attack.",
    "Drive":"Adds saturation and sustain. Listen for loss of chord detail.",
    "Boost":"Switches the extra boost stage on or off. Start at low Volume.",
    "Bass":"Controls low-end weight and the size of palm mutes.",
    "Middle":"Controls the body of chords and the prominence of single notes.",
    "Treble":"Controls high-end definition and pick attack.",
    "Bright":"Adds high-end sparkle. Switch off if attacks sound sharp.",
    "Contour":"Selects Vintage, Off or Modern voicing for the bass preamp.",
    "Cut":"Tames the upper frequencies. Raise it to soften a sharp top end.",
    "Presence":"Adjusts upper-edge bite. Try small moves after setting Treble.",
    "MidFreq":"Moves the frequency that Middle boosts or cuts.",
    "Level (dB)":"Trims the IR output. 50 is unity, 0 to 100 spans −6 to +6 dB.",
    "Mix":"Balances the processed sound against the direct signal.",
    "Speed":"Changes how fast the modulation travels.",
    "Width":"Sets the span of the pitch movement.",
    "Time":"Spaces echoes farther apart as you raise it. The raw control is not in milliseconds.",
    "Repeat":"Feeds echoes back into the delay. Raise slowly to avoid runaway repeats.",
    "Decay":"Sets how long the reverb tail rings.",
    "Damp":"Softens high frequencies as the reverb tail fades."
}
SPECIAL = {
    ("GATE","Sustain"):"Controls how quickly the gate closes as the note fades. Listen for clipped tails.",
    ("AMP","Level"):"Sets the amp output before Master scaling. Match loudness before comparing tones.",
    ("RVB","Tone"):"Sets the brightness of the room reflections.",
    ("EFX","Bass"):"Adjusts low frequencies before amp distortion.",
    ("EFX","Middle"):"Adjusts how strongly the midrange drives the amp.",
    ("EFX","Treble"):"Shapes the attack before amp distortion."
}
def guide(slots):
    entries = []
    models = ((s, m) for s in slots for m in s["models"])
    for (s,m),row in zip(models, ROWS, strict=True):
        kind,ref,sound,use,pair,tip = row.split("|")
        name,slot = m["name"],s["slot"]
        controls = {p["name"]:SPECIAL.get((slot,p["name"]), CONTROL[p["name"]]) for p in m["controls"]}
        entries.append(dict(slot=slot, name=name, kind=kind, ref=ref,
                            history=HISTORY.get(name),
                            sound=sound, use=use, pair=pair, tip=tip, knobs=controls))
    return dict(entries=entries)
