"""
title: Mighty Master
description: Offline Mighty Air lookup, QR comparison, effect guide and listening notes.
version: 1.1.2
"""
import asyncio

# BEGIN TOOL IMPORT
from tone import find, summary, card_result, explain, remember, notes
# END TOOL IMPORT


class Tools:
    async def tone_lookup(self, query: str, style: str = "") -> dict:
        """Find song, artist or preset. For a recommendation, call tone_preset immediately without intermediate text. Use the full song title. For two matching versions call tone_preset for each before replying. Optional style fallback: thrash, metal, rock, clean, lead, blues."""
        match, cards = find(query, style)
        candidates = [summary(c) for c in cards]
        result = {"match": match, "candidates": candidates}
        if len(cards) == 2 and (candidates[0].get("song") or
                                cards[1]["slug"] == cards[0]["slug"] + "-v-2"):
            result["show_both_refs"] = [item["ref"] for item in candidates]
        return result

    async def tone_preset(self, ref: str, output: str = ""):
        """Display preset settings and QR. Use returned ref. Optional output speakers or hd650."""
        try:
            return await asyncio.to_thread(card_result, ref, output)
        except ValueError as error:
            return {"error": str(error)}

    async def tone_adjust(self, ref: str, control: str, value: int, output: str = ""):
        """Display a new QR changing ONE control on ref. Absolute integer 0-100. Controls: bass, middle, treble, gain, level, presence, drive, tone, threshold, delay or reverb (mix)."""
        if type(value) is not int or not 0 <= value <= 100 or not control.isalpha() or "~" in control:
            return {"error":"Invalid control or value"}
        return await self.tone_preset(f"{ref}~{control.lower()}{value}", output)

    async def tone_effect(self, topic: str) -> dict:
        """Explain a Mighty Air block. Use gate, compressor, boost, distortion, eq, amp, ir, mod, delay or reverb."""
        return explain(topic)

    async def tone_history(self, ref: str, output: str) -> dict:
        """Read five recent listening notes for this exact ref and output speakers or hd650."""
        try:
            return {"ref":ref, "output":output, "observations":notes(ref, output)}
        except ValueError as error:
            return {"error":str(error)}

    async def tone_save(self, ref: str, output: str, note: str, section: str = "unknown",
                        pickup: str = "unknown", rating: int = 0, __messages__: list = None,
                        __metadata__: dict = None) -> dict:
        """Only on explicit save. Keep note in the original input language and quote it verbatim. Output speakers/hd650. Optional section rhythm/lead/clean/intro/solo, pickup bridge/neck/both, rating 1-5 if supplied."""
        try:
            return remember(ref, output, note, section, pickup, rating, __messages__, __metadata__ or {})
        except ValueError as error:
            return {"error":str(error)}
        except OSError:
            return {"error":"Local write failed. Check the journal before retrying."}
