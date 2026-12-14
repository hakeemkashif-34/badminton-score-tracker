package main

import (
	"context"
	"fmt"
	"testing"

	"google.golang.org/grpc/codes"
	"google.golang.org/grpc/status"

	"badminton-score-tracker/match_history/pb"
)

func sampleMatch(date string) *pb.Match {
	return &pb.Match{
		Date: date, Replay: false, FirstServer: "A", ScoreA: 2, ScoreB: 1, Winner: "", GameOver: false,
		Rallies: []*pb.Rally{
			{Number: 1, Winner: "A", Source: "landing", Call: "IN", Side: "B", HasSpot: true, XM: 9, YM: 2},
			{Number: 2, Winner: "B", Source: "landing", Call: "OUT", Side: "B", HasSpot: true, XM: 13.8, YM: 2, Line: "back line"},
			{Number: 3, Winner: "A", Source: "key"},
		},
	}
}

func newTestServer() *server {
	count := 0
	return newServer(NewMemoryStore(), func() string {
		count++
		return fmt.Sprintf("id-%d", count)
	})
}

func save(t *testing.T, s *server, match *pb.Match) string {
	t.Helper()
	reply, err := s.SaveMatch(context.Background(), &pb.SaveMatchRequest{Match: match})
	if err != nil {
		t.Fatal(err)
	}
	return reply.MatchId
}

func TestSaveGivesTheMatchAnID(t *testing.T) {
	s := newTestServer()

	id := save(t, s, sampleMatch("2026-12-12T21:53:57"))

	if id != "id-1" {
		t.Fatalf("id %q", id)
	}
	match, err := s.GetMatch(context.Background(), &pb.GetMatchRequest{MatchId: id})
	if err != nil {
		t.Fatal(err)
	}
	if match.MatchId != id || len(match.Rallies) != 3 || match.Rallies[1].Line != "back line" {
		t.Fatalf("got %v", match)
	}
}

func TestSaveWithoutADateOrCallsIsRefused(t *testing.T) {
	s := newTestServer()
	for _, match := range []*pb.Match{nil, {Date: "2026-12-12T21:53:57"}, {Rallies: sampleMatch("x").Rallies}} {
		_, err := s.SaveMatch(context.Background(), &pb.SaveMatchRequest{Match: match})
		if status.Code(err) != codes.InvalidArgument {
			t.Fatalf("%v: got %v", match, err)
		}
	}
}

func TestListIsNewestFirstWithoutTheCalls(t *testing.T) {
	s := newTestServer()
	older := save(t, s, sampleMatch("2026-11-01T10:00:00"))
	newer := save(t, s, sampleMatch("2026-12-13T10:00:00"))

	reply, err := s.ListMatches(context.Background(), &pb.ListMatchesRequest{})
	if err != nil {
		t.Fatal(err)
	}
	if len(reply.Matches) != 2 || reply.Matches[0].MatchId != newer || reply.Matches[1].MatchId != older {
		t.Fatalf("got %v", reply.Matches)
	}
	if reply.Matches[0].RallyCount != 3 || reply.Matches[0].ScoreA != 2 {
		t.Fatalf("summary %v", reply.Matches[0])
	}
}

func TestListLimit(t *testing.T) {
	s := newTestServer()
	for day := 1; day <= 5; day++ {
		save(t, s, sampleMatch(fmt.Sprintf("2026-12-0%dT10:00:00", day)))
	}

	reply, _ := s.ListMatches(context.Background(), &pb.ListMatchesRequest{Limit: 2})

	if len(reply.Matches) != 2 || reply.Matches[0].Date != "2026-12-05T10:00:00" {
		t.Fatalf("got %v", reply.Matches)
	}
}

func TestAttachRecording(t *testing.T) {
	s := newTestServer()
	id := save(t, s, sampleMatch("2026-12-12T21:53:57"))
	path := "s3://bucket/recordings/2026-12-12_21-53-57/2026-12-12_21-53-57.mp4"

	if _, err := s.AttachRecording(context.Background(), &pb.AttachRecordingRequest{MatchId: id, Recording: path}); err != nil {
		t.Fatal(err)
	}

	match, _ := s.GetMatch(context.Background(), &pb.GetMatchRequest{MatchId: id})
	if match.Recording != path {
		t.Fatalf("recording %q", match.Recording)
	}
}

func TestUnknownMatchIsNotFound(t *testing.T) {
	s := newTestServer()

	_, err := s.GetMatch(context.Background(), &pb.GetMatchRequest{MatchId: "nope"})
	if status.Code(err) != codes.NotFound {
		t.Fatalf("got %v", err)
	}
	_, err = s.AttachRecording(context.Background(), &pb.AttachRecordingRequest{MatchId: "nope", Recording: "s3://x"})
	if status.Code(err) != codes.NotFound {
		t.Fatalf("got %v", err)
	}
}
