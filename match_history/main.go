// The match history service: saves and reads matches in DynamoDB, over gRPC.
//
//	PORT               port to serve gRPC on (default 50051)
//	TABLE_NAME         the DynamoDB table (default badminton-matches, made by terraform/)
//	AWS_REGION         default us-east-2
//	DYNAMODB_ENDPOINT  only for DynamoDB Local in tests: the table is made if missing
//
// AWS credentials come from the usual places (the mounted ~/.aws from
// aws configure, or environment variables). None are in this code.
package main

import (
	"context"
	"crypto/rand"
	"encoding/hex"
	"fmt"
	"log"
	"net"
	"os"
	"os/signal"
	"syscall"
	"time"

	"google.golang.org/grpc"

	"badminton-score-tracker/match_history/pb"
)

func env(name, fallback string) string {
	if value := os.Getenv(name); value != "" {
		return value
	}
	return fallback
}

// newID is the date and time, so IDs sort by when they were saved, plus a random part.
func newID() string {
	random := make([]byte, 3)
	rand.Read(random)
	return time.Now().UTC().Format("20060102-150405") + "-" + hex.EncodeToString(random)
}

func main() {
	ctx := context.Background()
	port := env("PORT", "50051")
	endpoint := os.Getenv("DYNAMODB_ENDPOINT")
	store, err := NewDynamoStore(ctx, env("AWS_REGION", "us-east-2"), env("TABLE_NAME", "badminton-matches"), endpoint)
	if err != nil {
		log.Fatalf("Can't set up DynamoDB: %v", err)
	}
	if endpoint != "" {
		if err := store.EnsureTable(ctx); err != nil {
			log.Fatalf("Can't make the table in DynamoDB Local: %v", err)
		}
	}

	listener, err := net.Listen("tcp", ":"+port)
	if err != nil {
		log.Fatalf("Can't listen on port %s: %v", port, err)
	}
	server := grpc.NewServer()
	pb.RegisterMatchHistoryServer(server, newServer(store, newID))

	stop := make(chan os.Signal, 1)
	signal.Notify(stop, syscall.SIGINT, syscall.SIGTERM)
	go func() {
		<-stop
		server.GracefulStop()
	}()
	fmt.Printf("Match history: gRPC on port %s, DynamoDB table %s\n", port, store.table)
	if err := server.Serve(listener); err != nil {
		log.Fatal(err)
	}
}
