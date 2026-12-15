package main

import (
	"context"
	"errors"
	"sort"

	"google.golang.org/grpc/codes"
	"google.golang.org/grpc/status"

	"badminton-score-tracker/match_history/pb"
)

// ErrNotFound is returned by a Store for a match ID it doesn't have.
var ErrNotFound = errors.New("match not found")

// Store keeps matches: DynamoDB for real, memory in tests.
type Store interface {
	Save(ctx context.Context, match *pb.Match) error
	Get(ctx context.Context, id string) (*pb.Match, error)
	List(ctx context.Context) ([]*pb.MatchSummary, error)
	SetRecording(ctx context.Context, id, recording string) error
}

type server struct {
	pb.UnimplementedMatchHistoryServer
	store Store
	newID func() string
}

func newServer(store Store, newID func() string) *server {
	return &server{store: store, newID: newID}
}

func (s *server) SaveMatch(ctx context.Context, request *pb.SaveMatchRequest) (*pb.SaveMatchReply, error) {
	match := request.GetMatch()
	if match == nil || match.Date == "" || len(match.Rallies) == 0 {
		return nil, status.Error(codes.InvalidArgument, "a match needs a date and at least one call")
	}
	match.MatchId = s.newID()
	if err := s.store.Save(ctx, match); err != nil {
		return nil, status.Errorf(codes.Unavailable, "can't save the match: %v", err)
	}
	return &pb.SaveMatchReply{MatchId: match.MatchId}, nil
}

func (s *server) GetMatch(ctx context.Context, request *pb.GetMatchRequest) (*pb.Match, error) {
	match, err := s.store.Get(ctx, request.MatchId)
	if err != nil {
		return nil, storeError(err)
	}
	return match, nil
}

func (s *server) ListMatches(ctx context.Context, request *pb.ListMatchesRequest) (*pb.ListMatchesReply, error) {
	matches, err := s.store.List(ctx)
	if err != nil {
		return nil, storeError(err)
	}
	sort.SliceStable(matches, func(i, j int) bool { return matches[i].Date > matches[j].Date })
	if request.Limit > 0 && int(request.Limit) < len(matches) {
		matches = matches[:request.Limit]
	}
	return &pb.ListMatchesReply{Matches: matches}, nil
}

func (s *server) AttachRecording(ctx context.Context, request *pb.AttachRecordingRequest) (*pb.AttachRecordingReply, error) {
	if err := s.store.SetRecording(ctx, request.MatchId, request.Recording); err != nil {
		return nil, storeError(err)
	}
	return &pb.AttachRecordingReply{}, nil
}

func storeError(err error) error {
	if errors.Is(err, ErrNotFound) {
		return status.Error(codes.NotFound, err.Error())
	}
	return status.Errorf(codes.Unavailable, "DynamoDB: %v", err)
}

func summaryOf(match *pb.Match) *pb.MatchSummary {
	return &pb.MatchSummary{
		MatchId: match.MatchId, Date: match.Date, Replay: match.Replay,
		ScoreA: match.ScoreA, ScoreB: match.ScoreB, Winner: match.Winner, GameOver: match.GameOver,
		RallyCount: int32(len(match.Rallies)), Recording: match.Recording,
	}
}
