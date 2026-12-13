package main

import (
	"net/http"

	"github.com/prometheus/client_golang/prometheus"
	"github.com/prometheus/client_golang/prometheus/promhttp"
)

// metricsHandler serves /metrics for Prometheus: how many phones are
// connected to this hub right now. Each hub has its own registry, so
// each server counts only its own phones.
func metricsHandler(hub *Hub) http.Handler {
	registry := prometheus.NewRegistry()
	registry.MustRegister(prometheus.NewGaugeFunc(prometheus.GaugeOpts{
		Name: "scoreboard_phones_connected",
		Help: "Phones connected to the scoreboard right now.",
	}, func() float64 { return float64(hub.Count()) }))
	return promhttp.HandlerFor(registry, promhttp.HandlerOpts{})
}
