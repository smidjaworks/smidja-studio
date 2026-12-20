package page

// WebView2 names both frames of a message: the one that posted it (OriginInfo.Origin) and the
// window's top document (TopOrigin). A page the shell writes itself (NavigateToString, or HTML
// written into a blank page) is about:blank.

// Sources is the frame that posted a message and the window's top document, as Wails says them.
func Sources(origin, topOrigin string) (sender, top string) {
	return origin, topOrigin
}

// ownPage says whether source is a page the shell wrote itself (the splash, the failed start).
func ownPage(source string) bool { return source == "about:blank" }
