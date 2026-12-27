//go:build !linux && !darwin

package mlxrunner

import "errors"

func serveTerra(int, string) error {
	return errors.New("the Terra budget lock requires Linux or macOS")
}
