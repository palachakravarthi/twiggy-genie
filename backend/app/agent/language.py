"""Decides, in code, which language Genie should reply in. The model is only told the result.

A small model will drift into Hinglish after one Hinglish reply sits in the chat history, so the rule is
enforced per turn from the user's latest message instead of being left to the model's judgement.
"""
import re

_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
_WORD = re.compile(r"[a-z]+")

# Hindi words written in Roman letters. Words that are also common English ("do", "me", "to", "so", "the", "par")
# and food words ("dal", "roti", "khana": dish and restaurant names) are left out on purpose.
HINGLISH_MARKERS = frozenset("""
kya hai hain nahi nahin mujhe mujhko humko hamein hum tum aap aapko aapke aapka mera meri mere
chahiye chahie chahta chahti chahunga chahungi karo karna karni karein kijiye kariye
batao bataiye dikhao dikhaiye bhejo mangao mangwao dedo dena
kuch koi kaun kaise kyun kyu kitna kitne kitni
mein ka ki ko ek aur lekin magar toh bhi abhi pehle baad jaldi
accha achha acha theek thik sahi galat bilkul sirf
thoda thodi zyada jyada wala wali wale
yaar bhai ji haan
paise paisa rupaye
hoga hogi tha thi raha rahi rahe
""".split())


def reply_language(message: str) -> str:
    """'hinglish' if the message is written in Hindi or Hinglish, otherwise 'english'."""
    if _DEVANAGARI.search(message):
        return "hinglish"
    words = _WORD.findall(message.lower())
    return "hinglish" if any(w in HINGLISH_MARKERS for w in words) else "english"
