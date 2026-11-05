// Package picture fits a picture to a size for a model to look at: decoded, shrunk by averaging
// so its long side is at most the size asked for, and encoded again. A picture this cannot decode
// (WebP, say) is answered as it is when it is small enough, since a model reads those too.
package picture

import (
	"bytes"
	"errors"
	"image"
	"image/color"
	_ "image/gif" // decoders: the formats the board takes that the standard library reads
	"image/jpeg"
	"image/png"
	"net/http"
)

// MaxRaw is the most an undecodable picture may weigh to be answered as it is.
const MaxRaw = 4 << 20

// Fitted is a picture as answered: its bytes, their media type and its size.
type Fitted struct {
	Data          []byte
	MIME          string
	Width, Height int
}

// Fit answers data with its long side at most longest pixels.
func Fit(data []byte, longest int) (Fitted, error) {
	img, format, err := image.Decode(bytes.NewReader(data))
	if err != nil {
		if len(data) > MaxRaw {
			return Fitted{}, errors.New("this picture's format cannot be shrunk here and it is too large to send as it is")
		}
		return Fitted{Data: data, MIME: http.DetectContentType(data)}, nil
	}
	bounds := img.Bounds()
	w, h := bounds.Dx(), bounds.Dy()
	if max(w, h) > longest {
		img = shrink(img, longest)
		w, h = img.Bounds().Dx(), img.Bounds().Dy()
	} else if format == "png" || format == "jpeg" {
		return Fitted{Data: data, MIME: "image/" + format, Width: w, Height: h}, nil
	}
	var out bytes.Buffer
	if format == "jpeg" {
		err = jpeg.Encode(&out, img, &jpeg.Options{Quality: 85})
		return Fitted{Data: out.Bytes(), MIME: "image/jpeg", Width: w, Height: h}, err
	}
	err = png.Encode(&out, img)
	return Fitted{Data: out.Bytes(), MIME: "image/png", Width: w, Height: h}, err
}

// shrink is img with its long side longest, each pixel the average of the ones it covers.
func shrink(img image.Image, longest int) image.Image {
	src := img.Bounds()
	scale := float64(longest) / float64(max(src.Dx(), src.Dy()))
	w, h := max(1, int(float64(src.Dx())*scale+0.5)), max(1, int(float64(src.Dy())*scale+0.5))
	out := image.NewNRGBA(image.Rect(0, 0, w, h))
	for y := range h {
		y0, y1 := src.Min.Y+y*src.Dy()/h, src.Min.Y+max((y+1)*src.Dy()/h, y*src.Dy()/h+1)
		for x := range w {
			x0, x1 := src.Min.X+x*src.Dx()/w, src.Min.X+max((x+1)*src.Dx()/w, x*src.Dx()/w+1)
			out.Set(x, y, average(img, x0, y0, x1, y1))
		}
	}
	return out
}

func average(img image.Image, x0, y0, x1, y1 int) color.NRGBA {
	var r, g, b, a, n uint64
	for y := y0; y < y1; y++ {
		for x := x0; x < x1; x++ {
			c := color.NRGBAModel.Convert(img.At(x, y)).(color.NRGBA)
			r, g, b, a, n = r+uint64(c.R), g+uint64(c.G), b+uint64(c.B), a+uint64(c.A), n+1
		}
	}
	return color.NRGBA{uint8(r / n), uint8(g / n), uint8(b / n), uint8(a / n)}
}
