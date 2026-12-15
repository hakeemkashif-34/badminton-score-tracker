// The phone scoreboard: listens for score events in Redis and pushes them
// to every connected phone over a WebSocket.
//
//	REDIS_ADDR  Redis address (default localhost:6379)
//	PORT        port to serve on (default 8080)
//	HOST_IP     the Mac's local network address, for the printed link
//	RULES_ADDR  the rules service, for the ask box and match report (default localhost:50052)
package main

import (
	"context"
	"fmt"
	"log"
	"net/http"
	"os"

	"github.com/redis/go-redis/v9"
	"google.golang.org/grpc"
	"google.golang.org/grpc/credentials/insecure"

	"badminton-score-tracker/scoreboard_server/pb"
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

	// The connection is made when the first question or report is asked for.
	conn, err := grpc.NewClient(env("RULES_ADDR", "localhost:50052"), grpc.WithTransportCredentials(insecure.NewCredentials()))
	if err != nil {
		log.Fatalf("Bad RULES_ADDR: %v", err)
	}
	defer conn.Close()
	extras := Extras{Rules: pb.NewRulesClient(conn), CurrentMatch: currentMatchFrom(rdb)}

	fmt.Println(startMessage(os.Getenv("HOST_IP"), port))
	log.Fatal(http.ListenAndServe(":"+port, newMuxWith(hub, extras)))
}
