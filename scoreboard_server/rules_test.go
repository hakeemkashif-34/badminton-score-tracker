package main

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"net"
	"net/http"
	"net/http/httptest"
	"regexp"
	"strconv"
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
	return &pb.AskReply{Found: true, Answer: "Fault. The other player wins the rally.",
		Why: "Your racket touched the net.", Laws: []string{"13.4.1"}}, nil
}

func (f *fakeRules) MatchReport(ctx context.Context, request *pb.MatchReportRequest) (*pb.MatchReportReply, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.matches = append(f.matches, request.Match)
	match := request.Match
	return &pb.MatchReportReply{Report: &pb.MatchReport{
		ScoreA: match.ScoreA, ScoreB: match.ScoreB, Winner: match.Winner, Rallies: int32(len(match.Rallies)),
		PlayerA:     &pb.PlayerStats{Points: match.ScoreA, OutLines: map[string]int32{"back line": 1}, LongestRun: 2},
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
	if body["found"] != true || body["answer"] != "Fault. The other player wins the rally." ||
		body["why"] != "Your racket touched the net." {
		t.Fatalf("got %v", body)
	}
	if _, sent := body["laws"]; sent {
		t.Fatalf("the phone doesn't show law numbers, so they aren't sent: %v", body)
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
	if player := body["player_a"].(map[string]any); player["longest_run"].(float64) != 2 {
		t.Fatalf("player A's longest run %v", player)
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

func phonePage(t *testing.T) string {
	t.Helper()
	server := startExtras(t, Extras{})
	response, err := http.Get(server.URL + "/")
	if err != nil {
		t.Fatal(err)
	}
	defer response.Body.Close()
	body, _ := io.ReadAll(response.Body)
	return string(body)
}

func mustHave(t *testing.T, page string, wants ...string) {
	t.Helper()
	for _, want := range wants {
		if !strings.Contains(page, want) {
			t.Errorf("page has no %s", want)
		}
	}
}

func mustNotHave(t *testing.T, page string, unwanted ...string) {
	t.Helper()
	for _, bad := range unwanted {
		if strings.Contains(page, bad) {
			t.Errorf("page still has %s", bad)
		}
	}
}

func TestRulesBoxIsHiddenUntilTheRulesButtonIsTapped(t *testing.T) {
	html := phonePage(t)
	mustHave(t, html, `id="rules-button"`, ">Rules<")
	if !regexp.MustCompile(`<section[^>]*id="ask"[^>]*hidden`).MatchString(html) {
		t.Error("the rules box isn't hidden at the start")
	}
}

func TestRulesBoxHasNoExampleQuestion(t *testing.T) {
	mustNotHave(t, phonePage(t), "placeholder=", "I smashed")
}

func TestRulesBoxHasAMicThatHidesWhenTheBrowserBlocksIt(t *testing.T) {
	html := phonePage(t)
	mustHave(t, html, `id="mic-button"`, "webkitSpeechRecognition", "isSecureContext", "not-allowed")
	if !regexp.MustCompile(`<button[^>]*id="mic-button"[^>]*hidden`).MatchString(html) {
		t.Error("the mic button isn't hidden until speech recognition is known to work")
	}
}

func TestAnswerIsShownAsQuestionAnswerAndWhy(t *testing.T) {
	html := phonePage(t)
	mustHave(t, html, ">Question<", ">Answer<", ">Why<",
		`id="answer-question"`, `id="answer-short"`, `id="answer-why"`, "body.why")
}

func TestLawNumbersAreNotShown(t *testing.T) {
	mustNotHave(t, phonePage(t), `id="laws"`, "body.laws", `"Law "`)
}

func TestGameEndShowsAViewReportButton(t *testing.T) {
	html := phonePage(t)
	mustHave(t, html, `id="view-report"`, ">View Report<", `id="back-to-score"`)
	if !regexp.MustCompile(`<button[^>]*id="view-report"[^>]*hidden`).MatchString(html) {
		t.Error("the View Report button isn't hidden until the game ends")
	}
}

func TestReportHasTheTitleAndNoFinalScore(t *testing.T) {
	html := phonePage(t)
	mustHave(t, html, "🏸 Match Report")
	mustNotHave(t, html, `id="report-final"`, "report.score_a", "report.score_b")
}

func TestReportOrderIsMapThenStatsThenSummary(t *testing.T) {
	html := phonePage(t)
	mapAt := strings.Index(html, `id="court-map"`)
	statsAt := strings.Index(html, `id="report-stats"`)
	summaryAt := strings.Index(html, `id="report-summary"`)
	if mapAt < 0 || statsAt < 0 || summaryAt < 0 || !(mapAt < statsAt && statsAt < summaryAt) {
		t.Errorf("order: map %d, stats %d, summary %d", mapAt, statsAt, summaryAt)
	}
}

func TestReportStatsAreWordedForEachPlayer(t *testing.T) {
	html := phonePage(t)
	mustHave(t, html, `"Points won"`, `"by landing it IN"`, `"because the opponent hit it OUT"`,
		`"Points lost"`, `"by hitting it out of bounds"`, `"because the opponent landed it IN on your side"`,
		`"Longest streak of points"`)
	mustNotHave(t, html, "because the other player hit it OUT", "Points lost by hitting it OUT",
		"Longest run of points in a row")
}

func TestSummaryHeadingSaysAIOnlyWhenClaudeWroteIt(t *testing.T) {
	html := phonePage(t)
	mustHave(t, html, `id="report-summary-heading"`, `"AI Summary"`, "summary_from_ai")
	mustNotHave(t, html, "written from the stats")
}

func TestCourtMapLabelsEachHalfInBold(t *testing.T) {
	mustHave(t, phonePage(t), `"font-weight": 700`, "PLAYER A", "PLAYER B")
}

func TestCourtMapIsSidewaysWithNoCameraSideLabel(t *testing.T) {
	html := phonePage(t)
	mustNotHave(t, html, "camera side")
	box := regexp.MustCompile(`id="court-map" viewBox="([-\d.]+) ([-\d.]+) ([\d.]+) ([\d.]+)"`).FindStringSubmatch(html)
	if box == nil {
		t.Fatal("no viewBox on the court map")
	}
	width, _ := strconv.ParseFloat(box[3], 64)
	height, _ := strconv.ParseFloat(box[4], 64)
	if width <= height {
		t.Errorf("the map is %v wide and %v tall: not sideways", width, height)
	}
}

// cssRule is the body of one CSS rule on the page, such as ".ask".
func cssRule(t *testing.T, html, selector string) string {
	t.Helper()
	rule := regexp.MustCompile(`(?m)^\s*` + regexp.QuoteMeta(selector) + ` \{([^}]*)\}`).FindStringSubmatch(html)
	if rule == nil {
		t.Fatalf("no CSS rule for %s", selector)
	}
	return rule[1]
}

func TestRulesBoxOpensAtTheBottomWithoutCoveringTheScores(t *testing.T) {
	html := phonePage(t)
	// Not laid over the page: it takes its own space, and the scores shrink to make room.
	for _, selector := range []string{".ask", ".rules-button"} {
		if strings.Contains(cssRule(t, html, selector), "position: fixed") {
			t.Errorf("%s is laid over the scores", selector)
		}
	}
	message := strings.Index(html, `id="message"`)
	ask := strings.Index(html, `id="ask"`)
	button := strings.Index(html, `id="rules-button"`)
	if !(message < ask && ask < button) {
		t.Errorf("order: message %d, rules box %d, Rules button %d", message, ask, button)
	}
	mustHave(t, html, "container-type: size")  // the scores fit whatever room is left
}

func TestServeMessageStaysOnOneLine(t *testing.T) {
	html := phonePage(t)
	if !strings.Contains(cssRule(t, html, ".message"), "white-space: nowrap") {
		t.Error("the serve message can wrap")
	}
	mustHave(t, html, "function fitMessage", "fitMessage(")
}

func TestLiveLabelLooksLikeTheRulesButton(t *testing.T) {
	html := phonePage(t)
	if !regexp.MustCompile(`class="[^"]*\bpill\b[^"]*" id="game-label"`).MatchString(html) {
		t.Error("the LIVE / REPLAY label isn't a pill like the Rules button")
	}
	if !regexp.MustCompile(`class="[^"]*\bpill\b[^"]*" id="rules-button"`).MatchString(html) {
		t.Error("the Rules button isn't a pill")
	}
	mustNotHave(t, cssRule(t, html, ".game-label"), "var(--muted)")
}
