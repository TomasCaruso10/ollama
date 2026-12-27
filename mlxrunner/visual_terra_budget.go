//go:build linux || darwin

package mlxrunner

import (
	"context"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"

	"golang.org/x/sys/unix"
)

// Share the lab's existing slots and exclusive lock. No automatic rollover,
// refund on cancellation, or new ledger when a path is mistyped.
const (
	terraCap       = 1000 // US cents
	terraHold      = 10
	terraReceipt   = "USD 0.10 reserved\n"
	terraMaxOutput = 192
)

var errTerraBudget = errors.New("Terra budget unavailable")

func terraCharge(raw string) int {
	var in, out int
	if _, err := fmt.Sscanf(raw, terraReceipt+"%d %d", &in, &out); err != nil || in < 1 || in > 32000 || out < 0 || out > terraMaxOutput || raw != terraReceipt+fmt.Sprintf("%d %d\n", in, out) {
		return terraHold
	}
	// Twice nominal standard usage rounded up to a whole cent.
	return (2*(in+5*out) + 9999) / 10000
}

func terraReserve(ctx context.Context, dir string) (*os.File, error) {
	lock, err := os.OpenFile(filepath.Join(dir, ".lock"), os.O_CREATE|os.O_WRONLY|unix.O_NOFOLLOW, 0600)
	if err != nil {
		return nil, err
	}
	defer lock.Close()
	for {
		err = unix.Flock(int(lock.Fd()), unix.LOCK_EX|unix.LOCK_NB)
		if err == nil {
			break
		}
		if !errors.Is(err, unix.EWOULDBLOCK) {
			return nil, err
		}
		select {
		case <-ctx.Done():
			return nil, ctx.Err()
		case <-time.After(10 * time.Millisecond):
		}
	}
	entries, err := os.ReadDir(dir)
	if err != nil {
		return nil, err
	}
	spent, highest := 0, 0
	for _, item := range entries {
		name, slot := strings.CutSuffix(item.Name(), ".slot")
		if !slot {
			continue
		}
		n, err := strconv.Atoi(name)
		if err != nil || n < 1 || n > terraCap || !item.Type().IsRegular() {
			return nil, errTerraBudget
		}
		highest = max(highest, n)
		f, err := os.OpenFile(filepath.Join(dir, item.Name()), os.O_RDONLY|unix.O_NOFOLLOW, 0)
		if err != nil {
			return nil, err
		}
		b, err := io.ReadAll(io.LimitReader(f, 64))
		f.Close()
		if err != nil {
			return nil, err
		}
		spent += terraCharge(string(b))
		if spent+terraHold > terraCap {
			return nil, errTerraBudget
		}
	}
	if err := ctx.Err(); err != nil {
		return nil, err
	}
	f, err := os.OpenFile(filepath.Join(dir, fmt.Sprintf("%03d.slot", highest+1)), os.O_CREATE|os.O_EXCL|os.O_WRONLY|os.O_APPEND, 0600)
	if err != nil {
		return nil, err
	}
	if _, err = f.WriteString(terraReceipt); err == nil {
		err = f.Sync()
	}
	if err != nil {
		f.Close()
		return nil, err
	}
	return f, nil
}
