package board

import (
	"context"
	"encoding/base64"
	"errors"
	"fmt"
	"math"
	"os"
	"path/filepath"
	"strings"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/contract"
	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/picture"
)

const (
	// A picture's long side as the page places one (model.ts fitted), and the smallest side.
	pictureSide = 240
	minSide     = 16
	// A drawing's long side when no size is asked: as drawn, up to this.
	drawingSide = 480
	// What a picture is answered at for a model to see, when no size is asked.
	viewSide = 1024
	// The most a file may weigh, as the workbench's upload limit (web/wire.py MAX_UPLOAD_BYTES).
	maxUpload = 12 << 20
)

// The image files the board takes from a path.
var imageFiles = map[string]bool{".png": true, ".jpg": true, ".jpeg": true, ".webp": true, ".gif": true, ".bmp": true}

// fit is w×h scaled so its long side is side; never enlarged unless grow.
func fit(w, h, side float64, grow bool) (float64, float64) {
	scale := side / math.Max(math.Max(w, h), 1)
	if !grow {
		scale = math.Min(1, scale)
	}
	return math.Max(minSide, math.Round(w*scale)), math.Max(minSide, math.Round(h*scale))
}

// pictureBody is what the workbench is asked for: exactly one of a file, an entry, a render.
func pictureBody(in contract.AddPictureInput) (contract.BoardPictureBody, error) {
	given := 0
	for _, field := range []*string{in.File, in.LibraryId, in.RenderId} {
		if field != nil && *field != "" {
			given++
		}
	}
	if given != 1 {
		return contract.BoardPictureBody{}, errors.New("give exactly one of file, library_id and render_id")
	}
	switch {
	case in.LibraryId != nil && *in.LibraryId != "":
		return contract.BoardPictureBody{LibraryId: in.LibraryId}, nil
	case in.RenderId != nil && *in.RenderId != "":
		return contract.BoardPictureBody{RenderId: in.RenderId}, nil
	}
	upload, err := readUpload(*in.File)
	return contract.BoardPictureBody{Upload: upload}, err
}

func readUpload(path string) (*contract.BoardPictureBodyUpload, error) {
	if !imageFiles[strings.ToLower(filepath.Ext(path))] {
		return nil, fmt.Errorf("%s is not a picture the board takes (PNG, JPEG, WebP, GIF or BMP)", path)
	}
	info, err := os.Stat(path)
	if err != nil {
		return nil, fmt.Errorf("cannot read %s: %w", path, err)
	}
	if info.Size() > maxUpload {
		return nil, fmt.Errorf("%s is %d MB; the board takes 12 MB at most", path, info.Size()>>20)
	}
	data, err := os.ReadFile(path)
	if err != nil {
		return nil, fmt.Errorf("cannot read %s: %w", path, err)
	}
	return &contract.BoardPictureBodyUpload{Name: filepath.Base(path), Data: base64.StdEncoding.EncodeToString(data)}, nil
}

// AddPicture adds a picture from a file, the library or a render.
func (s *Service) AddPicture(ctx context.Context, in contract.AddPictureInput) (contract.Added, error) {
	body, err := pictureBody(in)
	if err != nil {
		return contract.Added{}, err
	}
	o, err := s.open(ctx, in.Board)
	if err != nil {
		return contract.Added{}, err
	}
	chosen, err := s.wb.Picture(ctx, body)
	if err != nil {
		return contract.Added{}, err
	}
	side, grow := float64(pictureSide), false
	if in.Size != nil {
		side, grow = float64(*in.Size), true
	}
	w, h := fit(float64(chosen.W), float64(chosen.H), side, grow)
	name := chosen.Name
	if in.Name != nil && *in.Name != "" {
		name = *in.Name
	}
	source := chosen.Source
	item := contract.BoardItem{Id: newID(o), Kind: contract.BoardItemKindPicture, W: w, H: h, Source: &source, Name: &name}
	if chosen.File != "" {
		item.File = &chosen.File
	}
	return s.add(ctx, o, item, in.Group, in.Near)
}

// drawn is the strokes moved to their own corner (a margin of half the widest pen round them),
// their points to a tenth, and the box they are in.
func drawn(strokes []contract.BoardStroke) ([]contract.BoardStroke, float64, float64, error) {
	left, top := math.Inf(1), math.Inf(1)
	right, bottom := math.Inf(-1), math.Inf(-1)
	widest := 1.0
	for i, stroke := range strokes {
		if len(stroke.Points) < 2 || len(stroke.Points)%2 != 0 {
			return nil, 0, 0, fmt.Errorf("stroke %d: points are x, y pairs, at least one", i+1)
		}
		widest = math.Max(widest, stroke.Size)
		for j := 0; j < len(stroke.Points); j += 2 {
			left, right = math.Min(left, stroke.Points[j]), math.Max(right, stroke.Points[j])
			top, bottom = math.Min(top, stroke.Points[j+1]), math.Max(bottom, stroke.Points[j+1])
		}
	}
	margin := math.Ceil(widest/2) + 2
	out := make([]contract.BoardStroke, len(strokes))
	for i, stroke := range strokes {
		points := make([]float64, len(stroke.Points))
		for j := range points {
			shift := left
			if j%2 == 1 {
				shift = top
			}
			points[j] = math.Round((stroke.Points[j]-shift+margin)*10) / 10
		}
		stroke.Points = points
		out[i] = stroke
	}
	return out, right - left + 2*margin, bottom - top + 2*margin, nil
}

// AddDrawing adds a drawing of the strokes given.
func (s *Service) AddDrawing(ctx context.Context, in contract.AddDrawingInput) (contract.Added, error) {
	strokes, vw, vh, err := drawn(in.Strokes)
	if err != nil {
		return contract.Added{}, err
	}
	o, err := s.open(ctx, in.Board)
	if err != nil {
		return contract.Added{}, err
	}
	side, grow := float64(drawingSide), false
	if in.Size != nil {
		side, grow = float64(*in.Size), true
	}
	w, h := fit(vw, vh, side, grow)
	item := contract.BoardItem{Id: newID(o), Kind: contract.BoardItemKindInk, W: w, H: h, Vw: &vw, Vh: &vh, Strokes: strokes}
	return s.add(ctx, o, item, in.Group, in.Near)
}

// ViewPicture answers a picture on the board as an image a model can see.
func (s *Service) ViewPicture(ctx context.Context, in contract.ViewPictureInput) (contract.PictureSeen, picture.Fitted, error) {
	o, err := s.open(ctx, in.Board)
	if err != nil {
		return contract.PictureSeen{}, picture.Fitted{}, err
	}
	item, err := o.thing(in.Id)
	if err != nil {
		return contract.PictureSeen{}, picture.Fitted{}, err
	}
	if item.Kind != contract.BoardItemKindPicture || item.Source == nil {
		return contract.PictureSeen{}, picture.Fitted{}, fmt.Errorf("%q is a %s, not a picture", in.Id, item.Kind)
	}
	data, _, err := s.wb.PictureFile(ctx, *item.Source)
	if err != nil {
		return contract.PictureSeen{}, picture.Fitted{}, err
	}
	side := viewSide
	if in.Size != nil {
		side = *in.Size
	}
	fitted, err := picture.Fit(data, side)
	if err != nil {
		return contract.PictureSeen{}, picture.Fitted{}, err
	}
	return contract.PictureSeen{Board: o.id, Id: item.Id, Name: title(item), Width: fitted.Width, Height: fitted.Height}, fitted, nil
}
