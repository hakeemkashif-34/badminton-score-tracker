package main

import (
	"testing"
	"time"
)

func receive(t *testing.T, ch <-chan []byte) string {
	t.Helper()
	select {
	case message := <-ch:
		return string(message)
	case <-time.After(time.Second):
		t.Fatal("no message")
		return ""
	}
}

func TestBroadcastReachesEveryPhone(t *testing.T) {
	hub := NewHub()
	first, _ := hub.Join()
	second, _ := hub.Join()

	hub.Broadcast([]byte(`{"type":"score"}`))

	if receive(t, first) != `{"type":"score"}` || receive(t, second) != `{"type":"score"}` {
		t.Fatal("a phone missed the score")
	}
}

func TestNewPhoneGetsTheLatestScore(t *testing.T) {
	hub := NewHub()
	hub.Broadcast([]byte("old"))
	hub.Broadcast([]byte("new"))

	_, latest := hub.Join()

	if string(latest) != "new" {
		t.Fatalf("got %q", latest)
	}
}

func TestNoLatestScoreBeforeTheFirstOne(t *testing.T) {
	_, latest := NewHub().Join()

	if latest != nil {
		t.Fatalf("got %q", latest)
	}
}

func TestPhoneThatLeftGetsNothing(t *testing.T) {
	hub := NewHub()
	ch, _ := hub.Join()
	hub.Leave(ch)

	hub.Broadcast([]byte("score"))

	if _, open := <-ch; open {
		t.Fatal("a phone that left still got the score")
	}
}

func TestSetLatestIsSentToNewPhonesOnly(t *testing.T) {
	hub := NewHub()
	ch, _ := hub.Join()

	hub.SetLatest([]byte("saved"))
	_, latest := hub.Join()

	if string(latest) != "saved" {
		t.Fatalf("got %q", latest)
	}
	select {
	case message := <-ch:
		t.Fatalf("got %q", message)
	default:
	}
}
