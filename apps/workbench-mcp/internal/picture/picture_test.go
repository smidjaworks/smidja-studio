package picture

import (
	"bytes"
	"image"
	"image/color"
	"image/png"
	"testing"
)

func pngOf(t *testing.T, w, h int, fill color.Color) []byte {
	t.Helper()
	img := image.NewNRGBA(image.Rect(0, 0, w, h))
	for y := range h {
		for x := range w {
			img.Set(x, y, fill)
		}
	}
	var out bytes.Buffer
	if err := png.Encode(&out, img); err != nil {
		t.Fatal(err)
	}
	return out.Bytes()
}

func TestALargePictureIsShrunkToTheLongSideAsked(t *testing.T) {
	red := color.NRGBA{200, 75, 44, 255}
	got, err := Fit(pngOf(t, 2000, 1000, red), 500)
	if err != nil {
		t.Fatal(err)
	}
	if got.Width != 500 || got.Height != 250 || got.MIME != "image/png" {
		t.Fatalf("%dx%d %s", got.Width, got.Height, got.MIME)
	}
	img, _, err := image.Decode(bytes.NewReader(got.Data))
	if err != nil {
		t.Fatal(err)
	}
	if c := color.NRGBAModel.Convert(img.At(100, 100)).(color.NRGBA); c != red {
		t.Fatalf("averaged to %v", c)
	}
}

func TestASmallPictureIsAnsweredAsItIs(t *testing.T) {
	data := pngOf(t, 64, 32, color.White)
	got, err := Fit(data, 1024)
	if err != nil || !bytes.Equal(got.Data, data) || got.Width != 64 {
		t.Fatalf("%+v, %v", got, err)
	}
}

func TestWhatCannotBeDecodedIsSentAsItIsOnlyWhenSmall(t *testing.T) {
	riff := append([]byte("RIFF\x00\x00\x00\x00WEBPVP8 "), make([]byte, 64)...)
	got, err := Fit(riff, 1024)
	if err != nil || got.MIME != "image/webp" {
		t.Fatalf("%+v, %v", got.MIME, err)
	}
	if _, err := Fit(append(riff, make([]byte, MaxRaw)...), 1024); err == nil {
		t.Fatal("a large undecodable picture was sent")
	}
}
