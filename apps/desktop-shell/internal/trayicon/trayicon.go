// Package trayicon draws the tray icon's states: the app's icon as it is, and the same icon with a
// small coloured dot in its lower right corner (working, waiting for the person, failed). It reads
// and writes .ico files whose images are PNG, as the app's icon is (branding/smidja-studio), so
// Windows still picks the size it wants from what it is given; elsewhere the tray takes one PNG
// (System, system_*.go).
package trayicon

import (
	"bytes"
	"encoding/binary"
	"errors"
	"image"
	"image/color"
	"image/draw"
	"image/png"
)

// The dots' colours, the page's tokens in plum dusk (style.css): --accent-ok, --accent-warn,
// --accent-danger, ringed in --bg-log so a dot reads on a light taskbar and a dark one.
var (
	Ok     = color.NRGBA{0x9a, 0xd4, 0x9a, 0xff}
	Warn   = color.NRGBA{0xf0, 0xbb, 0x5a, 0xff}
	Danger = color.NRGBA{0xf0, 0x6a, 0x5f, 0xff}
	ring   = color.NRGBA{0x1e, 0x17, 0x19, 0xff}
)

var errNoPNG = errors.New("the icon holds no PNG image")

// entry is one image of an .ico file.
type entry struct {
	width int // 256 for an entry whose size byte says 0
	data  []byte
}

// read is the PNG images of an .ico file; any other kind of image in it is left out.
func read(ico []byte) ([]entry, error) {
	if len(ico) < 6 || binary.LittleEndian.Uint16(ico[2:]) != 1 {
		return nil, errors.New("not an .ico file")
	}
	count := int(binary.LittleEndian.Uint16(ico[4:]))
	var entries []entry
	for i := range count {
		at := 6 + 16*i
		if at+16 > len(ico) {
			return nil, errors.New("the .ico file ends early")
		}
		size := int(binary.LittleEndian.Uint32(ico[at+8:]))
		offset := int(binary.LittleEndian.Uint32(ico[at+12:]))
		if offset < 0 || size < 0 || offset+size > len(ico) {
			return nil, errors.New("an image runs past the .ico file's end")
		}
		data := ico[offset : offset+size]
		if !bytes.HasPrefix(data, []byte("\x89PNG")) {
			continue
		}
		width := int(ico[at])
		if width == 0 {
			width = 256
		}
		entries = append(entries, entry{width: width, data: data})
	}
	if len(entries) == 0 {
		return nil, errNoPNG
	}
	return entries, nil
}

// write is an .ico file of entries.
func write(entries []entry) []byte {
	var out bytes.Buffer
	header := make([]byte, 6+16*len(entries))
	binary.LittleEndian.PutUint16(header[2:], 1)
	binary.LittleEndian.PutUint16(header[4:], uint16(len(entries)))
	offset := len(header)
	for i, e := range entries {
		at := 6 + 16*i
		side := byte(e.width)
		if e.width >= 256 {
			side = 0
		}
		header[at], header[at+1] = side, side
		binary.LittleEndian.PutUint16(header[at+4:], 1)
		binary.LittleEndian.PutUint16(header[at+6:], 32)
		binary.LittleEndian.PutUint32(header[at+8:], uint32(len(e.data)))
		binary.LittleEndian.PutUint32(header[at+12:], uint32(offset))
		offset += len(e.data)
	}
	out.Write(header)
	for _, e := range entries {
		out.Write(e.data)
	}
	return out.Bytes()
}

// Dotted is ico with a dot of colour in the lower right corner of each of its images.
func Dotted(ico []byte, colour color.NRGBA) ([]byte, error) {
	entries, err := read(ico)
	if err != nil {
		return nil, err
	}
	for i, e := range entries {
		if entries[i].data, err = DottedPNG(e.data, colour); err != nil {
			return nil, err
		}
	}
	return write(entries), nil
}

// DottedPNG is a PNG image with a dot of colour in its lower right corner.
func DottedPNG(picture []byte, colour color.NRGBA) ([]byte, error) {
	decoded, err := png.Decode(bytes.NewReader(picture))
	if err != nil {
		return nil, err
	}
	canvas := image.NewNRGBA(decoded.Bounds())
	draw.Draw(canvas, canvas.Bounds(), decoded, decoded.Bounds().Min, draw.Src)
	dot(canvas, colour)
	var out bytes.Buffer
	if err := png.Encode(&out, canvas); err != nil {
		return nil, err
	}
	return out.Bytes(), nil
}

// dot paints a filled circle, ringed, a little under half the image's side across, in its lower
// right corner.
func dot(canvas *image.NRGBA, colour color.NRGBA) {
	bounds := canvas.Bounds()
	side := bounds.Dx()
	diameter := float64(side) * 0.46
	edge := max(1, float64(side)/16)
	cx := float64(bounds.Max.X) - diameter/2
	cy := float64(bounds.Max.Y) - diameter/2
	outer, inner := diameter/2, diameter/2-edge
	for y := bounds.Min.Y; y < bounds.Max.Y; y++ {
		for x := bounds.Min.X; x < bounds.Max.X; x++ {
			dx, dy := float64(x)+0.5-cx, float64(y)+0.5-cy
			distance := dx*dx + dy*dy
			switch {
			case distance <= inner*inner:
				canvas.SetNRGBA(x, y, colour)
			case distance <= outer*outer:
				canvas.SetNRGBA(x, y, ring)
			}
		}
	}
}

// PNG is the icon's image nearest side wide (the next larger, else the largest), as PNG bytes.
func PNG(ico []byte, side int) ([]byte, error) {
	entries, err := read(ico)
	if err != nil {
		return nil, err
	}
	best := entries[0]
	for _, e := range entries[1:] {
		if fits(e.width, best.width, side) {
			best = e
		}
	}
	return best.data, nil
}

// fits says whether an image width wide serves side better than one best wide: the smallest that
// is at least side, or the largest when none is.
func fits(width, best, side int) bool {
	if best < side {
		return width > best
	}
	return width >= side && width < best
}
