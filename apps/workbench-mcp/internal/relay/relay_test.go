package relay

import (
	"context"
	"encoding/base64"
	"encoding/json"
	"errors"
	"sync/atomic"
	"testing"
	"time"

	"github.com/modelcontextprotocol/go-sdk/mcp"
)

func ptr[T any](v T) *T { return &v }

// fake is a workbench that answers each call from a table, and lists tools once it is up.
type fake struct {
	up      atomic.Bool
	asked   atomic.Int32 // how often the tool list was asked for
	tools   []Tool
	answers map[string]Answer
	sent    map[string]string
}

func (f *fake) Tools(context.Context) ([]Tool, error) {
	f.asked.Add(1)
	if !f.up.Load() {
		return nil, errors.New("the workbench is not running")
	}
	return f.tools, nil
}

func (f *fake) Call(_ context.Context, name string, args json.RawMessage) (Answer, error) {
	f.sent[name] = string(args)
	answer, ok := f.answers[name]
	if !ok {
		return Answer{}, errors.New("there is no thing zz on board 1; read_board names them (agent.no_thing)")
	}
	return answer, nil
}

func tool(name string) Tool {
	return Tool{Name: name, Description: "it " + name, InputSchema: json.RawMessage(`{"type":"object"}`), OutputSchema: json.RawMessage(`{"type":"object"}`)}
}

// connected is a client session on a server relaying to wb.
func connected(t *testing.T, server *mcp.Server) *mcp.ClientSession {
	t.Helper()
	clientEnd, serverEnd := mcp.NewInMemoryTransports()
	if _, err := server.Connect(context.Background(), serverEnd, nil); err != nil {
		t.Fatal(err)
	}
	client := mcp.NewClient(&mcp.Implementation{Name: "test", Version: "test"}, nil)
	s, err := client.Connect(context.Background(), clientEnd, nil)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { s.Close() })
	return s
}

func TestTheEmbeddedListIsTheWorkbenchsTools(t *testing.T) {
	tools, err := Embedded()
	if err != nil || len(tools) == 0 || tools[0].Name != "list_boards" {
		t.Fatalf("%v, %v", tools, err)
	}
	for _, tool := range tools {
		if tool.Description == "" || len(tool.InputSchema) == 0 {
			t.Errorf("%s is not whole", tool.Name)
		}
	}
	// list_boards only reads, and an agent is told so.
	if tools[0].Annotations == nil || !tools[0].Annotations.ReadOnlyHint {
		t.Errorf("list_boards is not marked read only: %+v", tools[0].Annotations)
	}
}

func TestACallIsForwardedAndItsAnswerMapped(t *testing.T) {
	read := "board 1 · \"ideas\" · 0 things"
	png := []byte("\x89PNG")
	wb := &fake{sent: map[string]string{}, answers: map[string]Answer{
		"add_note":     {Result: json.RawMessage(`{"board":"1","id":"n1","rev":4}`)},
		"read_board":   {Result: json.RawMessage(`{"board":"1","rev":3,"text":"x"}`), Text: &read},
		"view_picture": {Result: json.RawMessage(`{"id":"p"}`), Text: ptr("picture p"), Image: &Image{Data: base64.StdEncoding.EncodeToString(png), MIME: "image/png"}},
	}}
	server := mcp.NewServer(&mcp.Implementation{Name: "relay", Version: "test"}, nil)
	Register(server, wb, []Tool{tool("add_note"), tool("read_board"), tool("view_picture")})
	s := connected(t, server)

	done, err := s.CallTool(context.Background(), &mcp.CallToolParams{Name: "add_note", Arguments: map[string]any{"text": "# Lantern"}})
	if err != nil || done.IsError || wb.sent["add_note"] != `{"text":"# Lantern"}` {
		t.Fatalf("%v %+v sent %q", err, done, wb.sent["add_note"])
	}
	if got := done.Content[0].(*mcp.TextContent).Text; got != `{"board":"1","id":"n1","rev":4}` {
		t.Fatalf("a result with no words is read as it is: %q", got)
	}

	done, _ = s.CallTool(context.Background(), &mcp.CallToolParams{Name: "read_board", Arguments: map[string]any{}})
	if got := done.Content[0].(*mcp.TextContent).Text; got != read {
		t.Fatalf("%q", got)
	}

	done, _ = s.CallTool(context.Background(), &mcp.CallToolParams{Name: "view_picture", Arguments: map[string]any{"id": "p"}})
	image, ok := done.Content[0].(*mcp.ImageContent)
	if !ok || string(image.Data) != string(png) || image.MIMEType != "image/png" || done.Content[1].(*mcp.TextContent).Text != "picture p" {
		t.Fatalf("%+v", done.Content)
	}
}

func TestARefusalIsTheToolsAnswerAsText(t *testing.T) {
	wb := &fake{sent: map[string]string{}, answers: map[string]Answer{}}
	server := mcp.NewServer(&mcp.Implementation{Name: "relay", Version: "test"}, nil)
	Register(server, wb, []Tool{tool("relate")})
	done, err := connected(t, server).CallTool(context.Background(), &mcp.CallToolParams{Name: "relate", Arguments: map[string]any{}})
	if err != nil || !done.IsError || done.Content[0].(*mcp.TextContent).Text == "" {
		t.Fatalf("%v %+v", err, done)
	}
}

// listedAs waits until the client is offered exactly names, in any order.
func listedAs(t *testing.T, s *mcp.ClientSession, names ...string) {
	t.Helper()
	want := map[string]bool{}
	for _, name := range names {
		want[name] = true
	}
	var got []string
	for deadline := time.Now().Add(5 * time.Second); time.Now().Before(deadline); time.Sleep(20 * time.Millisecond) {
		listed, err := s.ListTools(context.Background(), nil)
		if err != nil {
			continue
		}
		got = got[:0]
		for _, tool := range listed.Tools {
			if want[tool.Name] {
				got = append(got, tool.Name)
			}
		}
		if len(got) == len(names) && len(listed.Tools) == len(names) {
			return
		}
	}
	t.Fatalf("never offered %v, last %v", names, got)
}

// askedTimes waits until the relay has asked wb for its tools at least n times.
func askedTimes(t *testing.T, wb *fake, n int32) {
	t.Helper()
	for deadline := time.Now().Add(5 * time.Second); wb.asked.Load() < n; time.Sleep(time.Millisecond) {
		if time.Now().After(deadline) {
			t.Fatalf("asked for the tools %d times, not %d", wb.asked.Load(), n)
		}
	}
}

func TestTheWorkbenchsListReplacesTheEmbeddedOneOnceItAnswers(t *testing.T) {
	wb := &fake{sent: map[string]string{}, tools: []Tool{tool("list_boards"), tool("draw_map")}}
	server := mcp.NewServer(&mcp.Implementation{Name: "relay", Version: "test"}, nil)
	offered := []Tool{tool("list_boards"), tool("old_tool")}
	Register(server, wb, offered)
	s := connected(t, server)
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	go Follow(ctx, server, wb, offered, nil, 10*time.Millisecond)
	// Asked twice while it is down: the first answer was taken in, and the embedded list stays.
	askedTimes(t, wb, 2)
	listedAs(t, s, "list_boards", "old_tool")
	wb.up.Store(true)
	// A tool the workbench added is offered; one it does not list is taken away.
	listedAs(t, s, "list_boards", "draw_map")
}

func TestAToolTheWorkbenchStopsListingIsRemovedLater(t *testing.T) {
	wb := &fake{sent: map[string]string{}, tools: []Tool{tool("list_boards"), tool("draw_map")}}
	server := mcp.NewServer(&mcp.Implementation{Name: "relay", Version: "test"}, nil)
	offered := []Tool{tool("list_boards"), tool("draw_map")}
	Register(server, wb, offered)
	s := connected(t, server)
	offered = Sync(server, wb, offered, []Tool{tool("list_boards")})
	listedAs(t, s, "list_boards")
	if len(offered) != 1 {
		t.Fatalf("%v", offered)
	}
}

func TestTheEmbeddedCopyLeavesOutWhatOnlyTheChatIsOffered(t *testing.T) {
	tools, err := forAgent([]byte(`{"tools": [
		{"name": "list_boards", "description": "d", "inputSchema": {"type": "object"}},
		{"name": "web_search", "description": "d", "inputSchema": {"type": "object"}, "chatOnly": true}
	]}`))
	if err != nil || len(tools) != 1 || tools[0].Name != "list_boards" {
		t.Fatalf("%+v, %v", tools, err)
	}
	embedded, _ := Embedded()
	for _, tool := range embedded {
		if tool.ChatOnly || tool.Name == "web_search" {
			t.Errorf("%s is the chat's, yet built in", tool.Name)
		}
	}
}

func TestALiveListNeverOffersWhatOnlyTheChatIsOffered(t *testing.T) {
	wb := &fake{sent: map[string]string{}}
	server := mcp.NewServer(&mcp.Implementation{Name: "relay", Version: "test"}, nil)
	s := connected(t, server)
	chat := tool("web_search")
	chat.ChatOnly = true
	offered := Sync(server, wb, nil, []Tool{tool("list_boards"), chat})
	listedAs(t, s, "list_boards")
	if len(offered) != 1 {
		t.Fatalf("%v", offered)
	}
}

func TestTheEmbeddedListSaysWhichToolsChangeNothingAndWhichReachOut(t *testing.T) {
	embedded, err := Embedded()
	if err != nil {
		t.Fatal(err)
	}
	for _, tool := range embedded {
		a := tool.Annotations
		if a == nil || a.Title == "" {
			t.Fatalf("%s has no annotations or title", tool.Name)
		}
		if tool.Name == "remove" && (a.DestructiveHint == nil || !*a.DestructiveHint) {
			t.Errorf("remove is not marked destructive")
		}
		if tool.Name == "add_note" && (a.DestructiveHint == nil || *a.DestructiveHint) {
			t.Errorf("add_note is marked destructive")
		}
		if a.OpenWorldHint == nil || *a.OpenWorldHint {
			t.Errorf("%s reaches out of the workbench", tool.Name)
		}
	}
}

func grouped(name string, groups ...string) Tool {
	t := tool(name)
	t.Groups = groups
	return t
}

func names(tools []Tool) []string {
	var said []string
	for _, tool := range tools {
		said = append(said, tool.Name)
	}
	return said
}

func TestAPickOffersTheToolsOfItsGroupsOnly(t *testing.T) {
	tools := []Tool{grouped("read_board", "board", "recipes"), grouped("tag", "tags"), grouped("run_recipe", "recipes"), tool("old_tool")}
	pick, err := ParsePick(" recipes ,", Groups(tools))
	if err != nil {
		t.Fatal(err)
	}
	// A tool a workbench from before groups lists has none, and is offered whatever is picked.
	if got := names(pick.Offered(tools)); len(got) != 3 || got[0] != "read_board" || got[1] != "run_recipe" || got[2] != "old_tool" {
		t.Fatalf("%v", got)
	}
	if every, _ := ParsePick("", Groups(tools)); len(every.Offered(tools)) != 4 {
		t.Fatalf("no pick is every tool")
	}
}

func TestAGroupNoToolIsInIsRefusedNamingTheGroups(t *testing.T) {
	_, err := ParsePick("board,boards", []string{"board", "tags"})
	if err == nil || err.Error() != `--tools: there is no group "boards"; the groups are board, tags` {
		t.Fatalf("%v", err)
	}
}

func TestTheEmbeddedListPutsEveryToolInAGroup(t *testing.T) {
	embedded, _ := Embedded()
	for _, tool := range embedded {
		if len(tool.Groups) == 0 {
			t.Errorf("%s is in no group", tool.Name)
		}
	}
	if got := Groups(embedded); len(got) != 8 || got[0] != "board" || got[2] != "files" || got[3] != "library" || got[5] != "renders" || got[6] != "sprites" || got[7] != "tags" {
		t.Fatalf("%v", got)
	}
	pick := Pick{"board"}
	if n := len(pick.Offered(embedded)); n != 19 {
		t.Fatalf("board offers %d tools, not 19", n)
	}
	// The sprite tools, with the lists they name their ids from (the pictures, the characters)
	// and the four only an agent has.
	if n := len(Pick{"sprites"}.Offered(embedded)); n != 15 {
		t.Fatalf("sprites offers %d tools, not 15", n)
	}
}

func TestFollowingKeepsThePick(t *testing.T) {
	wb := &fake{sent: map[string]string{}, tools: []Tool{grouped("list_boards", "board"), grouped("tag", "tags")}}
	wb.up.Store(true)
	server := mcp.NewServer(&mcp.Implementation{Name: "relay", Version: "test"}, nil)
	s := connected(t, server)
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	go Follow(ctx, server, wb, nil, Pick{"tags"}, 10*time.Millisecond)
	listedAs(t, s, "tag")
}

func TestAGroupTheRunningWorkbenchIsTooOldForIsNotRefused(t *testing.T) {
	old := []Tool{grouped("list_boards", "board")}
	known, err := Known(old)
	if err != nil {
		t.Fatal(err)
	}
	pick, err := ParsePick("library", known)
	if err != nil || len(pick.Offered(old)) != 0 {
		t.Fatalf("%v, %v", pick, err)
	}
}
