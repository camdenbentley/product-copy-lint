"""Phrase lists used by the linter.

Each entry is (phrase, suggestion). Phrases are matched case-insensitively on word
boundaries. Keep phrases specific enough that ordinary product copy is not flagged
for a single everyday word.
"""

# Stock ecommerce / AI-copy phrases that could describe almost any product.
GENERIC_PHRASES = [
    ("elevate your", "say what actually improves for the buyer"),
    ("elevate the", "say what actually improves for the buyer"),
    ("take your", "drop the 'take your X to the next level' framing; state the benefit"),
    ("to the next level", "state the concrete benefit instead"),
    ("game changer", "explain the specific change it makes"),
    ("game-changer", "explain the specific change it makes"),
    ("must-have", "say who needs it and why"),
    ("must have for", "say who needs it and why"),
    ("look no further", "delete; start with the product"),
    ("whether you're", "name the actual use case"),
    ("whether you are", "name the actual use case"),
    ("perfect for any occasion", "name the occasions"),
    ("perfect for every occasion", "name the occasions"),
    ("designed with you in mind", "delete or replace with a design detail"),
    ("experience the difference", "describe the difference"),
    ("experience the ultimate", "describe what makes it good"),
    ("unlock the", "say what the buyer gets"),
    ("unlock your", "say what the buyer gets"),
    ("indulge in", "describe the product plainly"),
    ("treat yourself", "describe the product plainly"),
    ("say goodbye to", "state the problem it solves concretely"),
    ("say hello to", "state the benefit concretely"),
    ("in today's fast-paced world", "delete the throat-clearing intro"),
    ("in today's world", "delete the throat-clearing intro"),
    ("in the world of", "delete the throat-clearing intro"),
    ("nestled", "use a plain verb"),
    ("a testament to", "state the fact directly"),
    ("stands as a testament", "state the fact directly"),
    ("delve", "use a plain verb"),
    ("tapestry", "describe it plainly"),
    ("embark on", "use a plain verb"),
    ("it's not just", "state what it is"),
    ("not just a", "state what it is"),
    ("more than just", "state what it is"),
    ("redefine", "describe the actual change"),
    ("revolutionize", "describe the actual change"),
    ("revolutionise", "describe the actual change"),
    ("unparalleled", "give the comparison or spec"),
    ("unmatched", "give the comparison or spec"),
    ("second to none", "give the comparison or spec"),
    ("meticulously crafted", "say how or from what it is made"),
    ("meticulously designed", "say what design choice was made"),
    ("crafted with care", "say how or from what it is made"),
    ("thoughtfully designed", "say what design choice was made"),
    ("thoughtfully crafted", "say how or from what it is made"),
    ("seamless", "describe what is easy about it"),
    ("seamlessly", "describe what is easy about it"),
    ("effortlessly", "describe what is easy about it"),
    ("effortless", "describe what is easy about it"),
    ("boasts", "use 'has'"),
    ("a wide range of", "list the options"),
    ("wide array of", "list the options"),
    ("plethora", "list the options"),
    ("dive into", "use a plain verb"),
    ("harness the", "use a plain verb"),
    ("at the end of the day", "delete"),
    ("look and feel", "describe the material or finish"),
    ("timeless elegance", "describe the style concretely"),
    ("adds a touch of", "describe what it adds"),
    ("the perfect blend of", "name the qualities and give evidence"),
    ("perfect blend of", "name the qualities and give evidence"),
    ("where style meets", "describe the style concretely"),
    ("your go-to", "say when the buyer would use it"),
    ("one-stop shop", "say what you sell"),
    ("shop now", "fine in an ad, usually noise in a description"),
    ("don't miss out", "delete the pressure line or give a real reason"),
    ("limited time only", "only keep if the limit is real"),
]

# Hype adjectives: weak on their own, a problem when stacked.
HYPE_WORDS = [
    "amazing", "incredible", "stunning", "gorgeous", "exceptional", "extraordinary",
    "ultimate", "premium", "luxurious", "exquisite", "remarkable", "fantastic",
    "perfect", "best", "unbeatable", "superior", "awesome", "wonderful", "brilliant",
    "flawless", "breathtaking", "magnificent", "superb", "outstanding",
]

# Leftover chatbot text that should never reach a storefront.
CHATBOT_RESIDUE = [
    "as an ai", "as a language model", "i cannot", "i can't assist", "certainly!",
    "sure! here", "here's a product description", "here is a product description",
    "here is the product description", "here's the product description",
    "i hope this helps", "let me know if you", "feel free to", "regenerate response",
    "chatgpt", "[insert", "[product name]", "[brand]", "[your brand]", "{product",
    "{{", "lorem ipsum", "todo:", "tbd", "xxx", "your text here", "placeholder",
]

# Claims that can create legal or platform-policy risk without substantiation.
RISKY_CLAIMS = [
    ("cure", "health claims like 'cure' need substantiation and may violate ad policies"),
    ("cures", "health claims like 'cures' need substantiation and may violate ad policies"),
    ("heal", "health claims need substantiation"),
    ("heals", "health claims need substantiation"),
    ("treats", "health claims need substantiation"),
    ("prevents disease", "health claims need substantiation"),
    ("clinically proven", "only keep with a cited study"),
    ("clinically tested", "only keep with a cited study"),
    ("doctor recommended", "only keep with documented endorsements"),
    ("doctor-recommended", "only keep with documented endorsements"),
    ("fda approved", "only keep if literally true for this product"),
    ("fda-approved", "only keep if literally true for this product"),
    ("100% safe", "absolute safety claims are hard to defend"),
    ("completely safe", "absolute safety claims are hard to defend"),
    ("no side effects", "absolute safety claims are hard to defend"),
    ("guaranteed results", "guarantee claims need clear terms"),
    ("miracle", "miracle claims undermine trust and can violate ad policies"),
    ("detox", "vague health claim; describe what it does"),
    ("anti-aging", "cosmetic/health claim; describe the observable effect"),
    ("best in the world", "superlatives need evidence"),
    ("#1", "ranking claims need a source"),
    ("number one", "ranking claims need a source"),
    ("risk-free", "only keep if the terms make it true"),
    ("risk free", "only keep if the terms make it true"),
    ("eco-friendly", "vague environmental claim; say what makes it so"),
    ("eco friendly", "vague environmental claim; say what makes it so"),
    ("chemical-free", "everything is made of chemicals; name what is absent"),
    ("chemical free", "everything is made of chemicals; name what is absent"),
    ("non-toxic", "only keep if tested; otherwise name what is absent"),
]

# Words that usually signal a concrete, checkable detail.
SPEC_UNITS = [
    "mm", "cm", "m", "km", "in", "inch", "inches", "ft", "feet", "yd",
    "g", "kg", "mg", "oz", "lb", "lbs", "ml", "l", "litre", "liter", "fl oz",
    "mah", "w", "watt", "watts", "v", "volt", "hz", "gb", "tb", "mb",
    "hour", "hours", "hr", "hrs", "minute", "minutes", "min", "day", "days",
    "week", "weeks", "month", "months", "year", "years", "%", "gsm", "denier",
    "°c", "°f", "pack", "pcs", "pieces", "count", "ct",
]

MATERIALS = [
    "cotton", "linen", "wool", "merino", "cashmere", "silk", "leather", "suede",
    "polyester", "nylon", "spandex", "elastane", "lycra", "rayon", "viscose",
    "modal", "bamboo", "hemp", "denim", "canvas", "fleece", "down", "ceramic",
    "porcelain", "glass", "stainless steel", "steel", "aluminium", "aluminum",
    "brass", "copper", "titanium", "wood", "oak", "walnut", "bamboo", "cork",
    "silicone", "rubber", "plastic", "acrylic", "resin", "marble", "stone",
    "sterling silver", "gold", "silver", "platinum", "zinc", "alloy",
]
