package main

import (
	"crypto/rand"
	"strings"
)

// No I, L, O or U, which are easily mistaken for something else. The game's longer codes use the same letters.
const (
	codeLetters = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
	codeLength  = 6
)

func newCode() string { return newLetters(codeLength) }

func newLetters(count int) string {
	b := make([]byte, count)
	rand.Read(b)
	for i := range b {
		b[i] = codeLetters[b[i]%byte(len(codeLetters))] // 32 letters, so all are equally likely.
	}
	return string(b)
}

func readCode(typed string) string { return readLetters(typed, codeLength) }

// readLetters forgives lower case, spaces, dashes, and O for 0 or I and L for 1. Empty if it is not a code of that length.
func readLetters(typed string, count int) string {
	if len(typed) > 4*count {
		return ""
	}
	code := strings.NewReplacer(" ", "", "-", "", "O", "0", "I", "1", "L", "1").Replace(strings.ToUpper(typed))
	if len(code) != count || strings.Trim(code, codeLetters) != "" {
		return ""
	}
	return code
}
