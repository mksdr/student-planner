def subject_text_color(background):
    """Choose the higher-contrast text color for a stored hex subject color."""
    if not background.startswith("#"):
        return "black"

    channels = background[1:]
    if len(channels) == 3:
        channels = "".join(channel * 2 for channel in channels)
    rgb = [int(channels[index:index + 2], 16) / 255 for index in (0, 2, 4)]
    linear = [
        value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
        for value in rgb
    ]
    luminance = sum(value * weight for value, weight in zip(linear, (0.2126, 0.7152, 0.0722)))
    return "black" if luminance > 0.179 else "white"
