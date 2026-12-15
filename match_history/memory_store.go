package main

import (
	"context"
	"sync"

	"google.golang.org/protobuf/proto"

	"badminton-score-tracker/match_history/pb"
)

// MemoryStore keeps matches in memory, for the tests.
type MemoryStore struct {
	mu      sync.Mutex
	matches map[string]*pb.Match
}

func NewMemoryStore() *MemoryStore {
	return &MemoryStore{matches: make(map[string]*pb.Match)}
}

func (m *MemoryStore) Save(ctx context.Context, match *pb.Match) error {
	m.mu.Lock()
	defer m.mu.Unlock()
	m.matches[match.MatchId] = proto.Clone(match).(*pb.Match)
	return nil
}

func (m *MemoryStore) Get(ctx context.Context, id string) (*pb.Match, error) {
	m.mu.Lock()
	defer m.mu.Unlock()
	match, ok := m.matches[id]
	if !ok {
		return nil, ErrNotFound
	}
	return proto.Clone(match).(*pb.Match), nil
}

func (m *MemoryStore) List(ctx context.Context) ([]*pb.MatchSummary, error) {
	m.mu.Lock()
	defer m.mu.Unlock()
	summaries := make([]*pb.MatchSummary, 0, len(m.matches))
	for _, match := range m.matches {
		summaries = append(summaries, summaryOf(match))
	}
	return summaries, nil
}

func (m *MemoryStore) SetRecording(ctx context.Context, id, recording string) error {
	m.mu.Lock()
	defer m.mu.Unlock()
	match, ok := m.matches[id]
	if !ok {
		return ErrNotFound
	}
	match.Recording = recording
	return nil
}
