//go:build !windows

package update

import "errors"

// ErrWindowsOnly says an update cannot be installed here: only the Windows setup installs one, for
// now (docs/adr/0010).
var ErrWindowsOnly = errors.New("updates are installed by the Windows setup only, for now")

// Start starts nothing: the pending note is left as it is, and the update refused.
func Start(home string) error { return ErrWindowsOnly }
