package agenttools

import (
	"encoding/json"
	"testing"
)

func grouped(name string, groups ...string) Tool {
	return Tool{Name: name, Description: "it " + name, InputSchema: json.RawMessage(`{"type":"object"}`), Groups: groups}
}

func names(tools []Tool) []string {
	var said []string
	for _, tool := range tools {
		said = append(said, tool.Name)
	}
	return said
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

func TestAPickOffersTheToolsOfItsGroupsOnly(t *testing.T) {
	tools := []Tool{grouped("read_board", "board", "recipes"), grouped("tag", "tags"), grouped("run_recipe", "recipes"), grouped("old_tool")}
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
	if got := Groups(embedded); len(got) != 9 || got[0] != "board" || got[2] != "files" || got[3] != "library" || got[5] != "renders" || got[6] != "sprites" || got[7] != "tags" || got[8] != "voices" {
		t.Fatalf("%v", got)
	}
	pick := Pick{"board"}
	if n := len(pick.Offered(embedded)); n != 19 {
		t.Fatalf("board offers %d tools, not 19", n)
	}
	// The sprite tools, with the lists they name their ids from (the pictures, the characters)
	// and the four only an agent has.
	if n := len(Pick{"sprites"}.Offered(embedded)); n != 18 {
		t.Fatalf("sprites offers %d tools, not 18", n)
	}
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
