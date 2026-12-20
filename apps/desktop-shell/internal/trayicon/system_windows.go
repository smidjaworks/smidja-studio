package trayicon

import "image/color"

// System is the app's icon as Windows' tray and window take it: the .ico itself.
func System(ico []byte) []byte { return ico }

// DottedSystem is an icon System gave, with a dot of colour (an .ico here).
func DottedSystem(icon []byte, colour color.NRGBA) ([]byte, error) { return Dotted(icon, colour) }
