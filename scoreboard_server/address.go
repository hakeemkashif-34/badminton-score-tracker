package main

import "fmt"

// phoneURL is the address to open on a phone on the same Wi-Fi. hostIP is
// the Mac's local network address, passed in by run_game.py, since inside
// Docker the server can't see it.
func phoneURL(hostIP, port string) string {
	if hostIP == "" {
		hostIP = "localhost"
	}
	return fmt.Sprintf("http://%s:%s", hostIP, port)
}

func startMessage(hostIP, port string) string {
	return fmt.Sprintf("Phone scoreboard: open %s on your phone (same Wi-Fi as this Mac)", phoneURL(hostIP, port))
}
