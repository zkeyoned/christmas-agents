/* Photo Tree 的选项清单。网页（app.js）和 agent（agent/tree_agent.py）共用这一份。
   等号后面必须是纯 JSON（双引号、不写注释），Python 会把它当 JSON 读。 */
window.TREE_OPTIONS = {
  "style": {
    "tiers": "Photo tiers",
    "spiral": "Ribbon spiral",
    "evergreen": "Evergreen",
    "sparkle": "Sparkle cone",
    "lights": "Light spiral",
    "wire": "Golden rings",
    "tower": "Gift tower"
  },
  "colors": {
    "classic":  { "name": "Classic",   "a": "#d21f3c", "b": "#1f8a56", "c": "#f0c95c", "light": "#fff1c2", "tree": "#145c3a", "treeHi": "#2f9a63", "bg": "#07130d", "glow": "#e9c46a", "pole": "#d6b06a" },
    "frost":    { "name": "Frost",     "a": "#8fd3ff", "b": "#f2faff", "c": "#b9c7d8", "light": "#eaf7ff", "tree": "#235f7c", "treeHi": "#6fc0e0", "bg": "#050b14", "glow": "#8fd3ff", "pole": "#cfd9e6" },
    "candy":    { "name": "Candy",     "a": "#ff4d6d", "b": "#ffffff", "c": "#ff9ebb", "light": "#ffe3ec", "tree": "#a3223f", "treeHi": "#ff7d9c", "bg": "#14060b", "glow": "#ff8fab", "pole": "#ffd6e0" },
    "gold":     { "name": "Gold",      "a": "#f2c14e", "b": "#fff4d6", "c": "#b8862b", "light": "#fff0c0", "tree": "#7d5f1a", "treeHi": "#e3b74f", "bg": "#0f0a03", "glow": "#f2c14e", "pole": "#e6c27a" },
    "lilac":    { "name": "Lilac",     "a": "#b79cff", "b": "#f1eaff", "c": "#8a6fe0", "light": "#efe6ff", "tree": "#463686", "treeHi": "#a48cf0", "bg": "#0a0714", "glow": "#b79cff", "pole": "#d9c9a3" },
    "midnight": { "name": "Midnight",  "a": "#f0c95c", "b": "#3f63c4", "c": "#e8eefc", "light": "#fff1c2", "tree": "#14295c", "treeHi": "#3f63c4", "bg": "#040714", "glow": "#f0c95c", "pole": "#d6b06a" },
    "peppermint": { "name": "Peppermint", "a": "#e3263b", "b": "#ffffff", "c": "#2e9e5b", "light": "#fff5f5", "tree": "#1d6b44", "treeHi": "#3fb072", "bg": "#0b0f0c", "glow": "#ff8a8a", "pole": "#f3f3f3" },
    "rose":     { "name": "Rose gold", "a": "#e8a0a8", "b": "#fbe7dc", "c": "#c9875c", "light": "#ffe9df", "tree": "#7a4a4f", "treeHi": "#d99aa0", "bg": "#120a0b", "glow": "#f2b8a8", "pole": "#e2b48f" },
    "emerald":  { "name": "Emerald",   "a": "#2fbf71", "b": "#e9c46a", "c": "#0f6b45", "light": "#f4f1d0", "tree": "#0b4d33", "treeHi": "#24a065", "bg": "#03100a", "glow": "#e9c46a", "pole": "#d6b06a" }
  },
  "backdrop": {
    "night": "Night",
    "dusk": "Snowy dusk",
    "fireside": "Fireside",
    "window": "Cabin window",
    "globe": "Snow globe",
    "city": "City lights",
    "plaid": "Plaid",
    "aurora": "Aurora"
  },
  "topper": {
    "north": "North star",
    "star": "Gold star",
    "burst": "Starburst",
    "flake": "Snowflake",
    "heart": "Heart",
    "bow": "Bow",
    "hat": "Santa hat",
    "moon": "Moon"
  },
  "ornaments": {
    "ball": "Baubles",
    "star": "Stars",
    "diamond": "Gems",
    "cane": "Candy canes",
    "gift": "Gifts",
    "bell": "Bells",
    "bow": "Bows",
    "heart": "Hearts",
    "flake": "Snowflakes"
  },
  "extras": {
    "presents": "Presents underneath",
    "garland": "Bead garland",
    "glow": "Warm glow"
  },
  "hat": {
    "none": "No hats",
    "santa": "Santa hats",
    "antlers": "Reindeer antlers",
    "elf": "Elf hats",
    "bow": "Bows",
    "mix": "Mix it up"
  },
  "density": { "light": "Light", "full": "Full", "packed": "Packed" },
  "weather": {
    "snow": "Snow",
    "confetti": "Confetti",
    "hearts": "Hearts",
    "gold": "Gold flakes",
    "sparkle": "Twinkles",
    "clear": "Clear"
  },
  "intro": {
    "none": "None",
    "countdown": "3-2-1 countdown",
    "curtain": "Curtain reveal",
    "gift": "Gift box pop",
    "stardrop": "Falling star"
  },
  "outro": {
    "none": "None",
    "card": "Greeting card",
    "fireworks": "Fireworks",
    "polaroid": "Polaroid",
    "endcard": "Make yours"
  },
  "music": {
    "none": "No music",
    "jingle": "Jingle Bells",
    "deck": "Deck the Halls",
    "wish": "We Wish You a Merry Christmas",
    "silent": "Silent Night"
  },
  "length": { "6": "6 sec", "10": "10 sec", "15": "15 sec" },
  "motion": {
    "showoff": "Show off",
    "calm": "Calm spin",
    "party": "Party"
  },
  "defaults": {
    "style": "tiers", "colors": "classic", "backdrop": "night", "topper": "north",
    "ornaments": ["ball", "star", "diamond", "cane", "gift"], "extras": ["glow"],
    "hat": "none", "density": "full", "weather": "snow",
    "headline": "Merry Christmas", "note": "",
    "intro": "gift", "outro": "card", "music": "jingle", "length": "10", "motion": "showoff"
  },
  "looks": {
    "cozy":     { "name": "Cozy Cabin",  "set": { "style": "evergreen", "colors": "classic", "backdrop": "window", "topper": "star", "extras": ["presents", "garland", "glow"], "ornaments": ["ball", "cane", "gift", "bell"], "hat": "santa", "weather": "snow", "intro": "curtain", "outro": "card", "music": "jingle", "motion": "showoff" } },
    "globe":    { "name": "Snow Globe",  "set": { "style": "tiers", "colors": "classic", "backdrop": "globe", "topper": "north", "extras": ["presents", "glow"], "ornaments": ["ball", "star", "cane"], "hat": "santa", "weather": "snow", "intro": "gift", "outro": "polaroid", "music": "jingle", "motion": "showoff" } },
    "frozen":   { "name": "Frozen Night", "set": { "style": "sparkle", "colors": "frost", "backdrop": "aurora", "topper": "flake", "extras": ["glow"], "ornaments": ["ball", "flake", "diamond"], "hat": "none", "weather": "snow", "intro": "stardrop", "outro": "polaroid", "music": "silent", "motion": "calm" } },
    "candy":    { "name": "Candy Land",  "set": { "style": "spiral", "colors": "candy", "backdrop": "dusk", "topper": "bow", "extras": ["garland"], "ornaments": ["cane", "heart", "ball", "bow"], "hat": "elf", "weather": "confetti", "intro": "gift", "outro": "fireworks", "music": "deck", "motion": "showoff" } },
    "gala":     { "name": "Gold Gala",   "set": { "style": "wire", "colors": "gold", "backdrop": "night", "topper": "north", "extras": ["glow"], "ornaments": ["ball", "diamond", "star"], "hat": "none", "weather": "gold", "intro": "countdown", "outro": "card", "music": "wish", "motion": "showoff" } },
    "city":     { "name": "City Lights", "set": { "style": "lights", "colors": "midnight", "backdrop": "city", "topper": "burst", "extras": ["glow"], "ornaments": ["star", "ball"], "hat": "antlers", "weather": "sparkle", "intro": "countdown", "outro": "fireworks", "music": "jingle", "motion": "showoff" } },
    "sweet":    { "name": "Sweetheart",  "set": { "style": "tower", "colors": "rose", "backdrop": "fireside", "topper": "heart", "extras": ["glow", "garland"], "ornaments": ["heart", "bow", "ball"], "hat": "bow", "weather": "hearts", "intro": "stardrop", "outro": "card", "music": "silent", "motion": "calm" } },
    "party":    { "name": "Party Mode",  "set": { "style": "tiers", "colors": "peppermint", "backdrop": "plaid", "topper": "burst", "extras": ["presents", "garland"], "ornaments": ["ball", "cane", "gift", "star", "bell"], "hat": "mix", "weather": "confetti", "intro": "countdown", "outro": "fireworks", "music": "deck", "motion": "party", "density": "packed" } }
  },
  "elf": [
    { "words": ["cozy", "cosy", "warm", "cabin", "home", "family", "fireplace", "hygge"], "set": { "style": "evergreen", "backdrop": "window", "colors": "classic", "topper": "star", "extras": ["presents", "garland", "glow"], "music": "jingle" } },
    { "words": ["fire", "fireside", "candle"], "set": { "backdrop": "fireside" } },
    { "words": ["snow globe", "globe", "miniature", "tiny"], "set": { "backdrop": "globe", "outro": "polaroid" } },
    { "words": ["frozen", "ice", "icy", "winter", "frost", "blue", "elsa", "snowy"], "set": { "colors": "frost", "backdrop": "aurora", "topper": "flake", "weather": "snow", "style": "sparkle", "music": "silent" } },
    { "words": ["aurora", "northern lights", "magic", "magical"], "set": { "backdrop": "aurora", "intro": "stardrop" } },
    { "words": ["pink", "cute", "candy", "sweet", "kawaii", "sugar"], "set": { "colors": "candy", "style": "spiral", "topper": "bow", "weather": "confetti", "hat": "elf", "music": "deck" } },
    { "words": ["love", "romantic", "girlfriend", "boyfriend", "wife", "husband", "valentine", "babe", "honey", "partner", "crush"], "set": { "colors": "rose", "topper": "heart", "weather": "hearts", "ornaments": ["heart", "bow", "ball"], "hat": "bow", "music": "silent", "outro": "card" } },
    { "words": ["gold", "golden", "luxury", "fancy", "elegant", "classy", "gala", "glam", "new year"], "set": { "colors": "gold", "style": "wire", "weather": "gold", "topper": "north", "music": "wish", "intro": "countdown" } },
    { "words": ["party", "fun", "crazy", "wild", "friends", "squad", "office", "team", "coworkers"], "set": { "motion": "party", "outro": "fireworks", "intro": "countdown", "weather": "confetti", "hat": "mix", "music": "deck", "density": "packed" } },
    { "words": ["city", "new york", "nyc", "downtown", "lights", "times square"], "set": { "backdrop": "city", "style": "lights", "colors": "midnight", "topper": "burst" } },
    { "words": ["calm", "quiet", "peaceful", "chill", "silent", "simple", "minimal"], "set": { "motion": "calm", "music": "silent", "weather": "snow", "density": "light" } },
    { "words": ["classic", "traditional", "old school", "vintage", "grandma", "grandpa", "parents", "mom", "dad"], "set": { "colors": "classic", "style": "evergreen", "topper": "star", "music": "wish" } },
    { "words": ["peppermint", "candy cane", "red and white"], "set": { "colors": "peppermint", "ornaments": ["cane", "ball", "star"] } },
    { "words": ["green", "emerald", "forest"], "set": { "colors": "emerald" } },
    { "words": ["purple", "lilac", "lavender"], "set": { "colors": "lilac" } },
    { "words": ["navy", "midnight", "night sky", "starry"], "set": { "colors": "midnight", "backdrop": "night", "weather": "sparkle" } },
    { "words": ["cat", "cats", "kitty", "kitten", "dog", "dogs", "puppy", "pup", "pet", "pets"], "set": { "hat": "santa" } },
    { "words": ["reindeer", "rudolph", "antler", "antlers"], "set": { "hat": "antlers" } },
    { "words": ["elf", "elves", "workshop"], "set": { "hat": "elf" } },
    { "words": ["gift", "gifts", "present", "presents"], "set": { "extras": ["presents", "glow"], "intro": "gift", "style": "tower" } },
    { "words": ["fireworks", "celebrate", "celebration", "cheers"], "set": { "outro": "fireworks" } },
    { "words": ["curtain", "reveal", "show", "theater", "theatre"], "set": { "intro": "curtain" } },
    { "words": ["polaroid", "photo", "memories", "memory", "throwback"], "set": { "outro": "polaroid" } },
    { "words": ["jingle", "upbeat", "happy", "bells"], "set": { "music": "jingle" } },
    { "words": ["plaid", "flannel", "buffalo"], "set": { "backdrop": "plaid" } },
    { "words": ["sunset", "dusk", "evening"], "set": { "backdrop": "dusk" } }
  ]
};
