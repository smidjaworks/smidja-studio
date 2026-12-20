//go:build !windows

package page

// WebKitGTK says nothing of the frame that posted a message: Wails fills only OriginInfo.Origin,
// with the address the window shows (its top document). So the top is the sender, and the page
// posts only from its top document (lib/window_host.ts asks for window === window.top; Wails'
// guard keeps child frames off the reserved `wails:` messages). A page the shell writes itself is
// loaded by Wails with the address wails://.

// Sources is the frame that posted a message and the window's top document: both are the address
// the window shows.
func Sources(origin, _ string) (sender, top string) {
	return origin, origin
}

// ownPage says whether source is a page the shell wrote itself (the splash, the failed start).
func ownPage(source string) bool { return source == "wails://" || source == "wails:///" }
