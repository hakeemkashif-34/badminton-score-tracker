package main

import (
	"strings"
	"testing"
)

func TestPhoneURLUsesTheMacsAddress(t *testing.T) {
	if got := phoneURL("192.168.1.23", "8080"); got != "http://192.168.1.23:8080" {
		t.Fatalf("got %q", got)
	}
}

func TestPhoneURLWithoutAnAddressUsesLocalhost(t *testing.T) {
	if got := phoneURL("", "8080"); got != "http://localhost:8080" {
		t.Fatalf("got %q", got)
	}
}

func TestStartMessageSaysToOpenItOnThePhone(t *testing.T) {
	message := startMessage("192.168.1.23", "8080")
	if !strings.Contains(message, "http://192.168.1.23:8080") || !strings.Contains(message, "phone") {
		t.Fatalf("got %q", message)
	}
}
