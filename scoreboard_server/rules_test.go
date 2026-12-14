package main

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"net"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"testing"

	"google.golang.org/grpc"
	"google.golang.org/grpc/credentials/insecure"

	"badminton-score-tracker/scoreboard_server/pb"
)

// fakeRules is the Python rules service, as a Go gRPC server on a free port.
type fakeRules struct {
	pb.UnimplementedRulesServer
	mu        sync.Mutex
	questions []string
	matches   []*pb.Match
}

func (f *fakeRules) Ask(ctx context.Context, request *pb.AskRequest) (*pb.AskReply, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.questions = append(f.questions, request.Question)
	return &pb.AskReply{Found: true, Answer: "A fault (Law 13.4.1).", Laws: []string{"13.4.1"}}, nil
}

func (f *fakeRules) MatchReport(ctx context.Context, request *pb.MatchReportRequest) (*pb.MatchReportReply, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.matches = append(f.matches, request.Match)
	match := request.Match
	return &pb.MatchReportReply{Report: &pb.MatchReport{
		ScoreA: match.ScoreA, ScoreB: match.ScoreB, Winner: match.Winner, Rallies: int32(len(match.Rallies)),
		PlayerA:     &pb.PlayerStats{Points: match.ScoreA, OutLines: map[string]int32{"back line": 1}},
		PlayerB:     &pb.PlayerStats{Points: match.ScoreB},
		LongestRun:  &pb.Run{Player: "A", Points: 2},
		Landings:    []*pb.Landing{{XM: 9, YM: 2, Call: "IN", Side: "B"}},
		Summary:     "Player A won 2 to 0.",
		SummaryFromAi: true,
	}}, nil
}

func startRules(t *testing.T) (*fakeRules, pb.RulesClient) {
	t.Helper()
	listener, err := net.Listen("tcp", "localhost:0")
	if err != nil {
		t.Fatal(err)
	}
	fake := &fakeRules{}
	server := grpc.NewServer()
	pb.RegisterRulesServer(server, fake)
	go server.Serve(listener)
	t.Cleanup(server.Stop)
	conn, err := grpc.NewClient(listener.Addr().String(), grpc.WithTransportCredentials(insecure.NewCredentials()))
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { conn.Close() })
	return fake, pb.NewRulesClient(conn)
}

const currentMatch = `{"match_id": "", "date": "2026-12-12T21:53:57", "replay": true, "first_server": "A",
 "score_a": 2, "score_b": 0, "winner": "", "game_over": false, "recording": "",
 "rallies": [
  {"number": 1, "winner": "A", "source": "landing", "call": "IN", "side": "B", "has_spot": true, "x_m": 9.0, "y_m": 2.0, "line": ""},
  {"number": 2, "winner": "A", "source": "landing", "call": "OUT", "side": "A", "has_spot": true, "x_m": -0.3, "y_m": 2.0, "line": "back line"}]}`

func matchFrom(text string, err error) func(context.Context) ([]byte, error) {
	return func(context.Context) ([]byte, error) {
		if err != nil {
			return nil, err
		}
		return []byte(text), nil
	}
}

func startExtras(t *testing.T, extras Extras) *httptest.Server {
	t.Helper()
	server := httptest.NewServer(newMuxWith(NewHub(), extras))
	t.Cleanup(server.Close)
	return server
}

func decodeJSON(t *testing.T, response *http.Response) map[string]any {
	t.Helper()
	defer response.Body.Close()
	var body map[string]any
	if err := json.NewDecoder(response.Body).Decode(&body); err != nil {
		t.Fatal(err)
	}
	return body
}

func ask(t *testing.T, server *httptest.Server, question string) *http.Response {
	t.Helper()
	body, _ := json.Marshal(map[string]string{"question": question})
	response, err := http.Post(server.URL+"/api/ask", "application/json", strings.NewReader(string(body)))
	if err != nil {
		t.Fatal(err)
	}
	return response
}

func TestAskSendsTheQuestionToTheRulesServiceOverGRPC(t *testing.T) {
	fake, rules := startRules(t)
	server := startExtras(t, Extras{Rules: rules})

	response := ask(t, server, "I smashed, then my racket hit the net. Is it my point?")

	if response.StatusCode != http.StatusOK {
		t.Fatalf("status %d", response.StatusCode)
	}
	body := decodeJSON(t, response)
	if body["found"] != true || body["answer"] != "A fault (Law 13.4.1)." {
		t.Fatalf("got %v", body)
	}
	if laws := body["laws"].([]any); len(laws) != 1 || laws[0] != "13.4.1" {
		t.Fatalf("laws %v", laws)
	}
	if len(fake.questions) != 1 || !strings.Contains(fake.questions[0], "racket hit the net") {
		t.Fatalf("questions %v", fake.questions)
	}
}

func TestAnEmptyQuestionIsNotSent(t *testing.T) {
	fake, rules := startRules(t)
	server := startExtras(t, Extras{Rules: rules})

	response := ask(t, server, "   ")

	if response.StatusCode != http.StatusBadRequest {
		t.Fatalf("status %d", response.StatusCode)
	}
	if len(fake.questions) != 0 {
		t.Fatal("an empty question was sent")
	}
}

func TestAskOnlyTakesPost(t *testing.T) {
	_, rules := startRules(t)
	server := startExtras(t, Extras{Rules: rules})

	response, err := http.Get(server.URL + "/api/ask")
	if err != nil {
		t.Fatal(err)
	}
	if response.StatusCode != http.StatusMethodNotAllowed {
		t.Fatalf("status %d", response.StatusCode)
	}
}

func TestAskWithoutTheRulesServiceSaysSo(t *testing.T) {
	server := startExtras(t, Extras{})

	response := ask(t, server, "Is it in?")

	if response.StatusCode != http.StatusServiceUnavailable {
		t.Fatalf("status %d", response.StatusCode)
	}
	if body := decodeJSON(t, response); !strings.Contains(body["error"].(string), "rules service") {
		t.Fatalf("got %v", body)
	}
}

func TestReportSendsTheCurrentMatchToTheRulesServiceOverGRPC(t *testing.T) {
	fake, rules := startRules(t)
	server := startExtras(t, Extras{Rules: rules, CurrentMatch: matchFrom(currentMatch, nil)})

	response, err := http.Get(server.URL + "/api/report")
	if err != nil {
		t.Fatal(err)
	}
	if response.StatusCode != http.StatusOK {
		t.Fatalf("status %d", response.StatusCode)
	}
	body := decodeJSON(t, response)
	if body["score_a"].(float64) != 2 || body["summary"] != "Player A won 2 to 0." || body["summary_from_ai"] != true {
		t.Fatalf("got %v", body)
	}
	landings := body["landings"].([]any)
	if landing := landings[0].(map[string]any); landing["call"] != "IN" || landing["x_m"].(float64) != 9 {
		t.Fatalf("landing %v", landing)
	}
	if run := body["longest_run"].(map[string]any); run["player"] != "A" {
		t.Fatalf("run %v", run)
	}

	sent := fake.matches[0]
	if len(sent.Rallies) != 2 || sent.Rallies[1].Line != "back line" || !sent.Replay {
		t.Fatalf("sent %v", sent)
	}
}

func TestReportBeforeAnyGameSaysSo(t *testing.T) {
	_, rules := startRules(t)
	server := startExtras(t, Extras{Rules: rules, CurrentMatch: matchFrom("", errNoMatch)})

	response, err := http.Get(server.URL + "/api/report")
	if err != nil {
		t.Fatal(err)
	}
	if response.StatusCode != http.StatusNotFound {
		t.Fatalf("status %d", response.StatusCode)
	}
}

func TestReportWithoutTheRulesServiceSaysSo(t *testing.T) {
	server := startExtras(t, Extras{CurrentMatch: matchFrom(currentMatch, nil)})

	response, err := http.Get(server.URL + "/api/report")
	if err != nil {
		t.Fatal(err)
	}
	if response.StatusCode != http.StatusServiceUnavailable {
		t.Fatalf("status %d", response.StatusCode)
	}
}

func TestReportWhenRedisFailsSaysSo(t *testing.T) {
	_, rules := startRules(t)
	server := startExtras(t, Extras{Rules: rules, CurrentMatch: matchFrom("", errors.New("redis is down"))})

	response, err := http.Get(server.URL + "/api/report")
	if err != nil {
		t.Fatal(err)
	}
	if response.StatusCode != http.StatusServiceUnavailable {
		t.Fatalf("status %d", response.StatusCode)
	}
}

func TestPageHasTheAskBoxAndTheReport(t *testing.T) {
	server := startExtras(t, Extras{})

	response, err := http.Get(server.URL + "/")
	if err != nil {
		t.Fatal(err)
	}
	defer response.Body.Close()
	page, _ := io.ReadAll(response.Body)
	for _, want := range []string{"Ask the rules", `id="ask-form"`, `id="report"`, `id="court-map"`, "/api/report", "/api/ask"} {
		if !strings.Contains(string(page), want) {
			t.Errorf("page has no %s", want)
		}
	}
}
