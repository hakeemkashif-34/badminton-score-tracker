package main

import (
	"io"
	"net/http"
	"strings"
	"testing"
	"time"
)

func metricsText(t *testing.T, url string) string {
	t.Helper()
	response, err := http.Get(url + "/metrics")
	if err != nil {
		t.Fatal(err)
	}
	defer response.Body.Close()
	if response.StatusCode != http.StatusOK {
		t.Fatalf("status %d", response.StatusCode)
	}
	body, _ := io.ReadAll(response.Body)
	return string(body)
}

func TestMetricsShowNoPhonesAtTheStart(t *testing.T) {
	server := startServer(t, NewHub())

	if text := metricsText(t, server.URL); !strings.Contains(text, "scoreboard_phones_connected 0") {
		t.Fatalf("missing the phone count:\n%s", text)
	}
}

func TestMetricsCountConnectedPhones(t *testing.T) {
	hub := NewHub()
	server := startServer(t, hub)
	dial(t, server)
	dial(t, server)
	waitForPhones(t, hub, 2)

	if text := metricsText(t, server.URL); !strings.Contains(text, "scoreboard_phones_connected 2") {
		t.Fatalf("missing the phone count:\n%s", text)
	}
}

func TestMetricsGoDownWhenAPhoneLeaves(t *testing.T) {
	hub := NewHub()
	server := startServer(t, hub)
	phone := dial(t, server)
	waitForPhones(t, hub, 1)

	phone.Close()

	deadline := time.Now().Add(2 * time.Second)
	for !strings.Contains(metricsText(t, server.URL), "scoreboard_phones_connected 0") {
		if time.Now().After(deadline) {
			t.Fatal("the phone count didn't go back to 0")
		}
		time.Sleep(10 * time.Millisecond)
	}
}

func TestEachServerCountsOnlyItsOwnPhones(t *testing.T) {
	first := NewHub()
	firstServer := startServer(t, first)
	secondServer := startServer(t, NewHub())
	dial(t, firstServer)
	waitForPhones(t, first, 1)

	if text := metricsText(t, secondServer.URL); !strings.Contains(text, "scoreboard_phones_connected 0") {
		t.Fatalf("the second server counted the first one's phone:\n%s", text)
	}
}
