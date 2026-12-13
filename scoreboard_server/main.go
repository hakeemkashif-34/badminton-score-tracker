// The phone scoreboard: listens for score events in Redis and pushes them
// to every connected phone over a WebSocket.
//
//	REDIS_ADDR  Redis address (default localhost:6379)
//	PORT        port to serve on (default 8080)
//	HOST_IP     the Mac's local network address, for the printed link
package main

import (
	"context"
	"fmt"
	"log"
	"net/http"
	"os"

	"github.com/redis/go-redis/v9"
)

const (
	scoresChannel = "badminton:scores"
	scoreKey      = "badminton:score"
)

func env(name, fallback string) string {
	if value := os.Getenv(name); value != "" {
		return value
	}
	return fallback
}

func main() {
	ctx := context.Background()
	port := env("PORT", "8080")
	rdb := redis.NewClient(&redis.Options{Addr: env("REDIS_ADDR", "localhost:6379")})

	hub := NewHub()
	if latest, err := rdb.Get(ctx, scoreKey).Bytes(); err == nil {
		hub.SetLatest(latest)
	}
	sub := rdb.Subscribe(ctx, scoresChannel)
	if _, err := sub.Receive(ctx); err != nil {
		log.Fatalf("Can't subscribe to %s in Redis: %v", scoresChannel, err)
	}
	go relay(ctx, sub.Channel(), hub)

	fmt.Println(startMessage(os.Getenv("HOST_IP"), port))
	log.Fatal(http.ListenAndServe(":"+port, newMux(hub)))
}
