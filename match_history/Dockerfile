# Runs the Go tests that need no DynamoDB, then builds a small image with just the service.
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN go test ./... && CGO_ENABLED=0 go build -o /match_history .

FROM alpine:3.22
# CA certificates, so the service can reach DynamoDB over HTTPS.
RUN apk add --no-cache ca-certificates
COPY --from=build /match_history /match_history
EXPOSE 50051
ENTRYPOINT ["/match_history"]
