# Emails var.alert_email when this month's actual spending goes over
# $10 USD. Budgets are free for the first 2. Works on the free plan.
resource "aws_budgets_budget" "monthly" {
  name         = "badminton-score-tracker-monthly"
  budget_type  = "COST"
  limit_amount = "10"
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 100
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.alert_email]
  }
}
