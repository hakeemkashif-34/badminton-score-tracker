# Match history: one item per match, saved by the Go match history service
# when a game ends with Esc. On-demand billing: no cost when nothing is
# read or written, and a game is a handful of tiny writes.

resource "aws_dynamodb_table" "matches" {
  name         = "badminton-matches"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "match_id"

  attribute {
    name = "match_id"
    type = "S"
  }

  server_side_encryption {
    enabled = true
  }

  point_in_time_recovery {
    enabled = false
  }
}
