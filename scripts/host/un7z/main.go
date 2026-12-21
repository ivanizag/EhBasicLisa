// un7z writes to standard output the file of a 7z archive whose base name is
// NAME, as the Office System diskettes come in one archive on Bitsavers:
//
//	un7z ARCHIVE NAME > FILE
//
// Copied from LisaCompilationScripts (scripts/host/un7z, commit cdf9583).
package main

import (
	"fmt"
	"io"
	"os"
	"path"

	"github.com/bodgit/sevenzip"
)

func main() {
	if len(os.Args) != 3 {
		fmt.Fprintln(os.Stderr, "usage: un7z ARCHIVE NAME > FILE")
		os.Exit(2)
	}
	if err := extract(os.Args[1], os.Args[2]); err != nil {
		fmt.Fprintln(os.Stderr, "un7z:", err)
		os.Exit(1)
	}
}

func extract(archive, name string) error {
	r, err := sevenzip.OpenReader(archive)
	if err != nil {
		return err
	}
	defer r.Close()
	for _, f := range r.File {
		if path.Base(f.Name) != name {
			continue
		}
		rc, err := f.Open()
		if err != nil {
			return err
		}
		defer rc.Close()
		_, err = io.Copy(os.Stdout, rc)
		return err
	}
	return fmt.Errorf("%v has no %v", archive, name)
}
