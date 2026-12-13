package main

import (
	"context"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"github.com/gorilla/websocket"
	"github.com/redis/go-redis/v9"
)

func startServer(t *testing.T, hub *Hub) *httptest.Server {
	t.Helper()
	server := httptest.NewServer(newMux(hub))
	t.Cleanup(server.Close)
	return server
}

func dial(t *testing.T, server *httptest.Server) *websocket.Conn {
	t.Helper()
	url := "ws" + strings.TrimPrefix(server.URL, "http") + "/ws"
	conn, _, err := websocket.DefaultDialer.Dial(url, nil)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { conn.Close() })
	return conn
}

func read(t *testing.T, conn *websocket.Conn) string {
	t.Helper()
	conn.SetReadDeadline(time.Now().Add(2 * time.Second))
	_, message, err := conn.ReadMessage()
	if err != nil {
		t.Fatal(err)
	}
	return string(message)
}

// Joining happens just after the upgrade, so wait for it before broadcasting.
func waitForPhones(t *testing.T, hub *Hub, count int) {
	t.Helper()
	deadline := time.Now().Add(2 * time.Second)
	for hub.Count() < count {
		if time.Now().After(deadline) {
			t.Fatalf("only %d phones joined", hub.Count())
		}
		time.Sleep(5 * time.Millisecond)
	}
}

func TestPageIsServed(t *testing.T) {
	server := startServer(t, NewHub())

	response, err := http.Get(server.URL + "/")
	if err != nil {
		t.Fatal(err)
	}
	defer response.Body.Close()
	body, _ := io.ReadAll(response.Body)
	page := strings.ToLower(string(body))

	if response.StatusCode != http.StatusOK {
		t.Fatalf("status %d", response.StatusCode)
	}
	if !strings.Contains(response.Header.Get("Content-Type"), "text/html") {
		t.Fatalf("content type %q", response.Header.Get("Content-Type"))
	}
	for _, want := range []string{"#2f8cff", "#ff8a1f", "/ws", "serves from the"} {
		if !strings.Contains(page, want) {
			t.Errorf("page is missing %q", want)
		}
	}
}

func TestOtherPathsAreNotFound(t *testing.T) {
	server := startServer(t, NewHub())

	response, err := http.Get(server.URL + "/nothing-here")
	if err != nil {
		t.Fatal(err)
	}
	response.Body.Close()

	if response.StatusCode != http.StatusNotFound {
		t.Fatalf("status %d", response.StatusCode)
	}
}

func TestScoreIsPushedToAConnectedPhone(t *testing.T) {
	hub := NewHub()
	server := startServer(t, hub)
	phone := dial(t, server)
	waitForPhones(t, hub, 1)

	hub.Broadcast([]byte(`{"type":"score","score":{"A":1,"B":0}}`))

	if got := read(t, phone); got != `{"type":"score","score":{"A":1,"B":0}}` {
		t.Fatalf("got %q", got)
	}
}

func TestPhoneGetsTheLatestScoreWhenItConnects(t *testing.T) {
	hub := NewHub()
	hub.Broadcast([]byte(`{"type":"score","score":{"A":5,"B":3}}`))
	server := startServer(t, hub)

	phone := dial(t, server)

	if got := read(t, phone); got != `{"type":"score","score":{"A":5,"B":3}}` {
		t.Fatalf("got %q", got)
	}
}

func TestEveryPhoneGetsEveryScore(t *testing.T) {
	hub := NewHub()
	server := startServer(t, hub)
	phones := []*websocket.Conn{dial(t, server), dial(t, server)}
	waitForPhones(t, hub, 2)

	hub.Broadcast([]byte("1"))
	hub.Broadcast([]byte("2"))

	for _, phone := range phones {
		if read(t, phone) != "1" || read(t, phone) != "2" {
			t.Fatal("scores out of order or missing")
		}
	}
}

func TestClosedPhoneLeavesTheHub(t *testing.T) {
	hub := NewHub()
	server := startServer(t, hub)
	phone := dial(t, server)
	waitForPhones(t, hub, 1)

	phone.Close()

	deadline := time.Now().Add(2 * time.Second)
	for hub.Count() != 0 {
		if time.Now().After(deadline) {
			t.Fatal("the closed phone is still in the hub")
		}
		time.Sleep(5 * time.Millisecond)
	}
}

func TestRelayForwardsRedisScoreEvents(t *testing.T) {
	hub := NewHub()
	phone, _ := hub.Join()
	messages := make(chan *redis.Message, 2)
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	go relay(ctx, messages, hub)

	messages <- &redis.Message{Channel: "badminton:scores", Payload: `{"type":"score"}`}

	if got := receive(t, phone); got != `{"type":"score"}` {
		t.Fatalf("got %q", got)
	}
}

func TestRelayStopsWhenRedisCloses(t *testing.T) {
	messages := make(chan *redis.Message)
	done := make(chan struct{})
	go func() {
		relay(context.Background(), messages, NewHub())
		close(done)
	}()

	close(messages)

	select {
	case <-done:
	case <-time.After(time.Second):
		t.Fatal("relay kept running")
	}
}

func TestLabelIsAboveTheScoresAndHiddenUntilTheFirstScore(t *testing.T) {
	text := string(page)
	label := strings.Index(text, `id="game-label"`)
	scores := strings.Index(text, `class="cards"`)

	if label < 0 || scores < 0 || label > scores {
		t.Fatal("the LIVE or REPLAY label must come before the 2 scores")
	}
	tag := text[strings.LastIndex(text[:label], "<"):]
	tag = tag[:strings.Index(tag, ">")]
	if !strings.Contains(tag, "hidden") {
		t.Fatalf("the label should stay hidden until the first score says live or replay: %s", tag)
	}
}

func TestLiveGameShowsLiveAndReplayShowsReplay(t *testing.T) {
	text := string(page)
	for _, want := range []string{
		`event.replay ? "REPLAY" : "LIVE"`,
		`getElementById("game-label").textContent = gameLabel(event)`,
		`getElementById("game-label").hidden = false`,
	} {
		if !strings.Contains(text, want) {
			t.Errorf("page is missing %q", want)
		}
	}
}
