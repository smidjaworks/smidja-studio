//go:build !windows && !linux

package sidecar

import "syscall"

// deathSignal does nothing: only Linux sends a child a signal when its parent ends.
func deathSignal(*syscall.SysProcAttr) {}
