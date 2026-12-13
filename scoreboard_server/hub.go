package main

import "sync"

// phoneBuffer is how many scores can wait for a slow phone before it is dropped.
// A dropped phone reconnects and gets the latest score.
const phoneBuffer = 16

// Hub keeps the connected phones and the latest score event.
type Hub struct {
	mu     sync.Mutex
	phones map[chan []byte]struct{}
	latest []byte
}

func NewHub() *Hub {
	return &Hub{phones: make(map[chan []byte]struct{})}
}

// Join adds a phone. It returns the phone's channel and the latest score, if any.
func (h *Hub) Join() (chan []byte, []byte) {
	h.mu.Lock()
	defer h.mu.Unlock()
	ch := make(chan []byte, phoneBuffer)
	h.phones[ch] = struct{}{}
	return ch, h.latest
}

// Leave removes a phone and closes its channel.
func (h *Hub) Leave(ch chan []byte) {
	h.mu.Lock()
	defer h.mu.Unlock()
	if _, ok := h.phones[ch]; ok {
		delete(h.phones, ch)
		close(ch)
	}
}

// SetLatest keeps a score for phones that join later, without sending it.
func (h *Hub) SetLatest(message []byte) {
	h.mu.Lock()
	defer h.mu.Unlock()
	h.latest = message
}

// Broadcast sends a score to every phone and keeps it as the latest.
func (h *Hub) Broadcast(message []byte) {
	h.mu.Lock()
	defer h.mu.Unlock()
	h.latest = message
	for ch := range h.phones {
		select {
		case ch <- message:
		default:
			delete(h.phones, ch)
			close(ch)
		}
	}
}

// Count is how many phones are connected.
func (h *Hub) Count() int {
	h.mu.Lock()
	defer h.mu.Unlock()
	return len(h.phones)
}
