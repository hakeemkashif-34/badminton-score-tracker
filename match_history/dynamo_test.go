package main

// These run against DynamoDB Local in Docker, never a real AWS account:
//
//	docker run -d -p 8000:8000 amazon/dynamodb-local
//
// They are skipped if it isn't running. CI runs it.

import (
	"context"
	"errors"
	"fmt"
	"net"
	"net/url"
	"os"
	"testing"
	"time"

	"badminton-score-tracker/match_history/pb"
)

func localEndpoint(t *testing.T) string {
	t.Helper()
	endpoint := os.Getenv("DYNAMODB_ENDPOINT")
	if endpoint == "" {
		endpoint = "http://localhost:8000"
	}
	parsed, err := url.Parse(endpoint)
	if err != nil {
		t.Fatal(err)
	}
	conn, err := net.DialTimeout("tcp", parsed.Host, time.Second)
	if err != nil {
		t.Skip("DynamoDB Local isn't running. Start it with: docker run -d -p 8000:8000 amazon/dynamodb-local")
	}
	conn.Close()
	return endpoint
}

func localStore(t *testing.T) *DynamoStore {
	t.Helper()
	endpoint := localEndpoint(t)
	t.Setenv("AWS_ACCESS_KEY_ID", "local")
	t.Setenv("AWS_SECRET_ACCESS_KEY", "local")
	ctx := context.Background()
	table := fmt.Sprintf("test-matches-%d", time.Now().UnixNano())
	store, err := NewDynamoStore(ctx, "us-east-2", table, endpoint)
	if err != nil {
		t.Fatal(err)
	}
	if err := store.EnsureTable(ctx); err != nil {
		t.Fatal(err)
	}
	return store
}

func TestDynamoStoreRoundTrip(t *testing.T) {
	store := localStore(t)
	ctx := context.Background()
	match := sampleMatch("2026-12-12T21:53:57")
	match.MatchId = "m1"
	match.Replay = true

	if err := store.Save(ctx, match); err != nil {
		t.Fatal(err)
	}
	got, err := store.Get(ctx, "m1")
	if err != nil {
		t.Fatal(err)
	}
	if got.Date != match.Date || !got.Replay || got.ScoreA != 2 || len(got.Rallies) != 3 {
		t.Fatalf("got %v", got)
	}
	out := got.Rallies[1]
	if out.Call != "OUT" || out.Line != "back line" || out.XM != 13.8 || !out.HasSpot {
		t.Fatalf("rally %v", out)
	}
	if got.Rallies[2].Source != "key" || got.Rallies[2].HasSpot {
		t.Fatalf("key rally %v", got.Rallies[2])
	}
}

func TestDynamoStoreListAndRecording(t *testing.T) {
	store := localStore(t)
	ctx := context.Background()
	for i, date := range []string{"2026-11-01T10:00:00", "2026-12-13T10:00:00"} {
		match := sampleMatch(date)
		match.MatchId = fmt.Sprintf("m%d", i)
		if err := store.Save(ctx, match); err != nil {
			t.Fatal(err)
		}
	}

	if err := store.SetRecording(ctx, "m0", "s3://bucket/a.mp4"); err != nil {
		t.Fatal(err)
	}
	summaries, err := store.List(ctx)
	if err != nil {
		t.Fatal(err)
	}
	if len(summaries) != 2 {
		t.Fatalf("got %d", len(summaries))
	}
	got, _ := store.Get(ctx, "m0")
	if got.Recording != "s3://bucket/a.mp4" {
		t.Fatalf("recording %q", got.Recording)
	}
}

func TestDynamoStoreNotFound(t *testing.T) {
	store := localStore(t)
	ctx := context.Background()

	if _, err := store.Get(ctx, "nope"); !errors.Is(err, ErrNotFound) {
		t.Fatalf("got %v", err)
	}
	if err := store.SetRecording(ctx, "nope", "s3://x"); !errors.Is(err, ErrNotFound) {
		t.Fatalf("got %v", err)
	}
}
