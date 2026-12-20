//go:build !windows

package trayicon

import "image/color"

// systemSide is the side of the one image the tray is given: a StatusNotifierItem host scales it.
const systemSide = 64

// System is the app's icon as the tray and the window take it here: one PNG (Wails' Linux tray
// reads nothing else), the .ico's image nearest 64 px; nil when the .ico holds none.
func System(ico []byte) []byte {
	picture, err := PNG(ico, systemSide)
	if err != nil {
		return nil
	}
	return picture
}

// DottedSystem is an icon System gave, with a dot of colour (a PNG here).
func DottedSystem(icon []byte, colour color.NRGBA) ([]byte, error) { return DottedPNG(icon, colour) }
