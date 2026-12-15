package main

// The phone's "Ask the rules" box and match report. Both go to the Python
// rules service over gRPC (proto/rules.proto):
//
//	POST /api/ask     {"question": "..."}  -> Rules.Ask
//	GET  /api/report  the match in Redis   -> Rules.MatchReport

import (
	"context"
	"encoding/json"
	"errors"
	"net/http"
	"strings"
	"time"

	"github.com/redis/go-redis/v9"
	"google.golang.org/grpc/codes"
	"google.golang.org/grpc/status"
	"google.golang.org/protobuf/encoding/protojson"

	"badminton-score-tracker/scoreboard_server/pb"
)

const (
	matchKey = "badminton:match"
	// Claude can take a while to answer.
	rulesTimeout   = 60 * time.Second
	maxQuestionLen = 500
)

var errNoMatch = errors.New("no game yet")

// Extras are what the ask box and match report need. Either can be nil.
type Extras struct {
	Rules        pb.RulesClient
	CurrentMatch func(ctx context.Context) ([]byte, error)
}

// currentMatchFrom reads the match record the game service keeps in Redis.
func currentMatchFrom(rdb *redis.Client) func(ctx context.Context) ([]byte, error) {
	return func(ctx context.Context) ([]byte, error) {
		value, err := rdb.Get(ctx, matchKey).Bytes()
		if errors.Is(err, redis.Nil) || (err == nil && strings.TrimSpace(string(value)) == "null") {
			return nil, errNoMatch
		}
		return value, err
	}
}

func writeJSON(w http.ResponseWriter, code int, value any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	json.NewEncoder(w).Encode(value)
}

func writeError(w http.ResponseWriter, code int, message string) {
	writeJSON(w, code, map[string]string{"error": message})
}

// rulesError turns a gRPC error from the rules service into a message for the phone.
func rulesError(w http.ResponseWriter, err error) {
	switch status.Code(err) {
	case codes.Unavailable:
		writeError(w, http.StatusServiceUnavailable, "The rules service isn't ready yet. Try again in a moment.")
	case codes.DeadlineExceeded:
		writeError(w, http.StatusGatewayTimeout, "The rules service took too long. Try again.")
	default:
		writeError(w, http.StatusBadGateway, "The rules service had a problem: "+status.Convert(err).Message())
	}
}

func askHandler(extras Extras) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			writeError(w, http.StatusMethodNotAllowed, "Send the question with POST.")
			return
		}
		var body struct {
			Question string `json:"question"`
		}
		if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(&body); err != nil {
			writeError(w, http.StatusBadRequest, "Send {\"question\": \"...\"}.")
			return
		}
		question := strings.TrimSpace(body.Question)
		if question == "" {
			writeError(w, http.StatusBadRequest, "Type a question about the rules.")
			return
		}
		if len(question) > maxQuestionLen {
			writeError(w, http.StatusBadRequest, "That question is too long.")
			return
		}
		if extras.Rules == nil {
			writeError(w, http.StatusServiceUnavailable, "The rules service isn't running.")
			return
		}
		ctx, cancel := context.WithTimeout(r.Context(), rulesTimeout)
		defer cancel()
		reply, err := extras.Rules.Ask(ctx, &pb.AskRequest{Question: question})
		if err != nil {
			rulesError(w, err)
			return
		}
		// The law numbers stay in the rules service: the phone doesn't show them.
		writeJSON(w, http.StatusOK, map[string]any{"found": reply.Found, "answer": reply.Answer, "why": reply.Why})
	}
}

func reportHandler(extras Extras) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		if extras.CurrentMatch == nil {
			writeError(w, http.StatusServiceUnavailable, "The match isn't available.")
			return
		}
		text, err := extras.CurrentMatch(r.Context())
		if errors.Is(err, errNoMatch) {
			writeError(w, http.StatusNotFound, "No game yet.")
			return
		}
		if err != nil {
			writeError(w, http.StatusServiceUnavailable, "Can't read the match from Redis.")
			return
		}
		match := &pb.Match{}
		if err := (protojson.UnmarshalOptions{DiscardUnknown: true}).Unmarshal(text, match); err != nil {
			writeError(w, http.StatusInternalServerError, "The match in Redis can't be read.")
			return
		}
		if extras.Rules == nil {
			writeError(w, http.StatusServiceUnavailable, "The rules service isn't running.")
			return
		}
		ctx, cancel := context.WithTimeout(r.Context(), rulesTimeout)
		defer cancel()
		reply, err := extras.Rules.MatchReport(ctx, &pb.MatchReportRequest{Match: match})
		if err != nil {
			rulesError(w, err)
			return
		}
		out, err := protojson.MarshalOptions{UseProtoNames: true, EmitUnpopulated: true}.Marshal(reply.Report)
		if err != nil {
			writeError(w, http.StatusInternalServerError, err.Error())
			return
		}
		w.Header().Set("Content-Type", "application/json")
		w.Write(out)
	}
}
