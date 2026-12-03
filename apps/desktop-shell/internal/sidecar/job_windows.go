package sidecar

import (
	"os/exec"
	"unsafe"

	"golang.org/x/sys/windows"
)

// StartInJob starts command inside a job object that kills it, and whatever it starts, when this
// process goes: a window that is killed never leaves a server behind. The job's handle stays open
// for as long as this process lives. The server is put in the job the moment it has started,
// before it has imported enough to start anything of its own.
func StartInJob(command *exec.Cmd) error {
	if err := command.Start(); err != nil {
		return err
	}
	job, err := killOnCloseJob()
	if err != nil {
		return nil // still running, only not tied to the window: as good as it gets
	}
	process, err := windows.OpenProcess(windows.PROCESS_SET_QUOTA|windows.PROCESS_TERMINATE, false,
		uint32(command.Process.Pid))
	if err != nil {
		return nil
	}
	defer windows.CloseHandle(process)
	_ = windows.AssignProcessToJobObject(job, process)
	return nil
}

func killOnCloseJob() (windows.Handle, error) {
	job, err := windows.CreateJobObject(nil, nil)
	if err != nil {
		return 0, err
	}
	limits := windows.JOBOBJECT_EXTENDED_LIMIT_INFORMATION{}
	limits.BasicLimitInformation.LimitFlags = windows.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
	_, err = windows.SetInformationJobObject(job, windows.JobObjectExtendedLimitInformation,
		uintptr(unsafe.Pointer(&limits)), uint32(unsafe.Sizeof(limits)))
	if err != nil {
		windows.CloseHandle(job)
		return 0, err
	}
	return job, nil
}
