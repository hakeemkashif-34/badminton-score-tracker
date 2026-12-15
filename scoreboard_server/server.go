package main

import (
	"context"
	_ "embed"
	"net/http"

	"github.com/gorilla/websocket"
	"github.com/redis/go-redis/v9"
)

//go:embed static/index.html
var page []byte

// Phones on the local network open the page from the Mac's address.
var upgrader = websocket.Upgrader{CheckOrigin: func(*http.Request) bool { return true }}

func newMux(hub *Hub) http.Handler {
	return newMuxWith(hub, Extras{})
}

// newMuxWith also serves the ask box and match report (see rules.go).
func newMuxWith(hub *Hub, extras Extras) http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("/api/ask", askHandler(extras))
	mux.HandleFunc("/api/report", reportHandler(extras))
	mux.HandleFunc("/{$}", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/html; charset=utf-8")
		w.Write(page)
	})
	mux.Handle("/metrics", metricsHandler(hub))
	mux.HandleFunc("/ws", func(w http.ResponseWriter, r *http.Request) {
		conn, err := upgrader.Upgrade(w, r, nil)
		if err != nil {
			return // Upgrade has already replied with the error
		}
		servePhone(conn, hub)
	})
	return mux
}

// servePhone sends the latest score, then every new one, until the phone goes.
func servePhone(conn *websocket.Conn, hub *Hub) {
	defer conn.Close()
	ch, latest := hub.Join()
	defer hub.Leave(ch)

	// The page sends nothing, so a read only returns when the phone goes.
	gone := make(chan struct{})
	go func() {
		defer close(gone)
		for {
			if _, _, err := conn.ReadMessage(); err != nil {
				return
			}
		}
	}()

	if latest != nil && conn.WriteMessage(websocket.TextMessage, latest) != nil {
		return
	}
	for {
		select {
		case message, open := <-ch:
			if !open || conn.WriteMessage(websocket.TextMessage, message) != nil {
				return
			}
		case <-gone:
			return
		}
	}
}

// relay sends every score event from Redis to the phones.
func relay(ctx context.Context, messages <-chan *redis.Message, hub *Hub) {
	for {
		select {
		case message, open := <-messages:
			if !open {
				return
			}
			hub.Broadcast([]byte(message.Payload))
		case <-ctx.Done():
			return
		}
	}
}
