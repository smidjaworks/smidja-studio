// Command winres writes rsrc_windows_amd64.syso, which `go build` links into Smidja Studio.exe:
// its icon (what Explorer, the taskbar and the shortcuts show, and resource 3, which Wails' dialogs
// use), its version, and the manifest Wails needs (Common Controls v6 for its dialogs, per-monitor
// DPI awareness).
//
//	go run ./cmd/winres -icon ../asset-workbench/branding/smidja-studio/smidja-studio.ico -version 1.2.0
package main

import (
	"flag"
	"fmt"
	"os"

	"github.com/tc-hib/winres"
	"github.com/tc-hib/winres/version"
)

func main() {
	iconPath := flag.String("icon", "", "the .ico file")
	versionText := flag.String("version", "0.0.0", "the app's version, as in asset-workbench's pyproject.toml")
	output := flag.String("o", "rsrc_windows_amd64.syso", "where the object file goes")
	flag.Parse()
	if err := write(*iconPath, *versionText, *output); err != nil {
		fmt.Fprintln(os.Stderr, "winres:", err)
		os.Exit(1)
	}
}

func write(iconPath, versionText, output string) error {
	resources := winres.ResourceSet{}
	if err := setIcon(&resources, iconPath); err != nil {
		return err
	}
	resources.SetManifest(winres.AppManifest{
		ExecutionLevel:      winres.AsInvoker,
		DPIAwareness:        winres.DPIPerMonitorV2,
		UseCommonControlsV6: true,
		LongPathAware:       true,
	})
	resources.SetVersionInfo(versionInfo(versionText))
	file, err := os.Create(output)
	if err != nil {
		return err
	}
	defer file.Close()
	return resources.WriteObject(file, winres.ArchAMD64)
}

func setIcon(resources *winres.ResourceSet, iconPath string) error {
	file, err := os.Open(iconPath)
	if err != nil {
		return err
	}
	defer file.Close()
	icon, err := winres.LoadICO(file)
	if err != nil {
		return err
	}
	return resources.SetIcon(winres.ID(3), icon)
}

func versionInfo(text string) version.Info {
	info := version.Info{}
	info.SetFileVersion(text)
	info.SetProductVersion(text)
	for key, value := range map[string]string{
		version.ProductName:      "Smidja Studio",
		version.FileDescription:  "Smidja Studio",
		version.OriginalFilename: "Smidja Studio.exe",
		version.CompanyName:      "ppincak",
		version.LegalCopyright:   "ppincak",
	} {
		_ = info.Set(version.LangDefault, key, value)
	}
	return info
}
