# Runs the Go tests, then builds a small image with just the server.
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN go test ./... && CGO_ENABLED=0 go build -o /scoreboard .

FROM scratch
COPY --from=build /scoreboard /scoreboard
EXPOSE 8080
ENTRYPOINT ["/scoreboard"]
