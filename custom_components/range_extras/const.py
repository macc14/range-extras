"""Constants for Range Extras."""

DOMAIN = "range_extras"
SMARTTHINGS = "smartthings"
MAIN = "main"

# SmartThings mode name -> name shown to people. Only modes that take a time.
MODES = {
    "Bake": "Bake",
    "ConvectionBake": "Convection bake",
    "ConvectionRoast": "Convection roast",
    "AirFryMax": "Air fry",
}

# Modes that SmartThings' standard ovenOperatingState command does not accept.
SAMSUNG_ONLY_MODES = {"AirFryMax"}
