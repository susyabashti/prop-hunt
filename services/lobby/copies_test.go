package main

import (
	"os"
	"testing"
	"time"
)

func TestOnlyCopiesWeKnow(t *testing.T) {
	s := newSite(t)
	key := s.ask("/v1/accounts", 201, object{"name": "Ada"})["key"] // Without a list every copy may play.
	list := t.TempDir() + "/copies"
	s.w.copies = &copies{file: list, logf: t.Logf}
	write := func(text string, at time.Time) {
		t.Helper()
		if err := os.WriteFile(list, []byte(text), 0o600); err != nil {
			t.Fatal(err)
		}
		if err := os.Chtimes(list, at, at); err != nil {
			t.Fatal(err)
		}
	}
	refused := func(path string, q object) {
		t.Helper()
		if got := s.ask(path, 403, q); got["error"] != "unknown_copy" {
			t.Errorf("%s gives %v", path, got)
		}
	}
	day := time.Date(2027, 1, 1, 12, 0, 0, 0, time.UTC)
	refused("/v1/me", object{"key": key, "copy": "c0ffee"}) // A list that is missing lets nobody in.
	write("# Released on 1 January\nC0FFEE version 1\n\n", day)
	s.ask("/v1/me", 200, object{"key": key, "copy": "c0ffee"})
	for _, wrong := range []string{"", "#", "c0ffe", "version", "beef"} {
		refused("/v1/me", object{"key": key, "copy": wrong})
		refused("/v1/accounts", object{"name": "Otto", "copy": wrong})
		refused("/v1/lobbies", object{"key": key, "copy": wrong, "version": 15, "map": "village", "team_size": 4, "official": true})
		refused("/v1/quick", object{"key": key, "copy": wrong, "version": 15, "maps": []string{"village"}, "team_size": 4})
	}
	write("beef version 2\n", day.Add(time.Hour)) // While the service runs.
	s.ask("/v1/me", 200, object{"key": key, "copy": "beef"})
	refused("/v1/me", object{"key": key, "copy": "c0ffee"})
	os.Remove(list)
	s.ask("/v1/me", 200, object{"key": key, "copy": "beef"}) // What it knew still counts.
}
