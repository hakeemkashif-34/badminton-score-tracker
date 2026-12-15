package main

// One item per match, keyed by match_id. The calls are a list of maps in
// the item: a game is at most about 60 calls, far below the 400 KB item limit.

import (
	"context"
	"errors"
	"fmt"
	"time"

	"github.com/aws/aws-sdk-go-v2/aws"
	"github.com/aws/aws-sdk-go-v2/config"
	"github.com/aws/aws-sdk-go-v2/feature/dynamodb/attributevalue"
	"github.com/aws/aws-sdk-go-v2/service/dynamodb"
	"github.com/aws/aws-sdk-go-v2/service/dynamodb/types"

	"badminton-score-tracker/match_history/pb"
)

type DynamoStore struct {
	client *dynamodb.Client
	table  string
}

// NewDynamoStore uses the real DynamoDB, or DynamoDB Local if endpoint is set.
func NewDynamoStore(ctx context.Context, region, table, endpoint string) (*DynamoStore, error) {
	cfg, err := config.LoadDefaultConfig(ctx, config.WithRegion(region))
	if err != nil {
		return nil, err
	}
	client := dynamodb.NewFromConfig(cfg, func(options *dynamodb.Options) {
		if endpoint != "" {
			options.BaseEndpoint = aws.String(endpoint)
		}
	})
	return &DynamoStore{client: client, table: table}, nil
}

// EnsureTable makes the table if it's missing. Only for DynamoDB Local:
// the real table is made by Terraform.
func (d *DynamoStore) EnsureTable(ctx context.Context) error {
	_, err := d.client.CreateTable(ctx, &dynamodb.CreateTableInput{
		TableName:            aws.String(d.table),
		BillingMode:          types.BillingModePayPerRequest,
		AttributeDefinitions: []types.AttributeDefinition{{AttributeName: aws.String("match_id"), AttributeType: types.ScalarAttributeTypeS}},
		KeySchema:            []types.KeySchemaElement{{AttributeName: aws.String("match_id"), KeyType: types.KeyTypeHash}},
	})
	var exists *types.ResourceInUseException
	if err != nil && !errors.As(err, &exists) {
		return err
	}
	waiter := dynamodb.NewTableExistsWaiter(d.client)
	return waiter.Wait(ctx, &dynamodb.DescribeTableInput{TableName: aws.String(d.table)}, 30*time.Second)
}

// item and rally are how a match looks in DynamoDB.
type item struct {
	MatchID     string  `dynamodbav:"match_id"`
	Date        string  `dynamodbav:"date"`
	Replay      bool    `dynamodbav:"replay"`
	FirstServer string  `dynamodbav:"first_server"`
	ScoreA      int32   `dynamodbav:"score_a"`
	ScoreB      int32   `dynamodbav:"score_b"`
	Winner      string  `dynamodbav:"winner"`
	GameOver    bool    `dynamodbav:"game_over"`
	Recording   string  `dynamodbav:"recording"`
	RallyCount  int32   `dynamodbav:"rally_count"`
	Rallies     []rally `dynamodbav:"rallies"`
}

type rally struct {
	Number  int32   `dynamodbav:"number"`
	Winner  string  `dynamodbav:"winner"`
	Source  string  `dynamodbav:"source"`
	Call    string  `dynamodbav:"call"`
	Side    string  `dynamodbav:"side"`
	HasSpot bool    `dynamodbav:"has_spot"`
	XM      float64 `dynamodbav:"x_m"`
	YM      float64 `dynamodbav:"y_m"`
	Line    string  `dynamodbav:"line"`
}

func toItem(match *pb.Match) item {
	rallies := make([]rally, len(match.Rallies))
	for i, r := range match.Rallies {
		rallies[i] = rally{r.Number, r.Winner, r.Source, r.Call, r.Side, r.HasSpot, r.XM, r.YM, r.Line}
	}
	return item{
		MatchID: match.MatchId, Date: match.Date, Replay: match.Replay, FirstServer: match.FirstServer,
		ScoreA: match.ScoreA, ScoreB: match.ScoreB, Winner: match.Winner, GameOver: match.GameOver,
		Recording: match.Recording, RallyCount: int32(len(rallies)), Rallies: rallies,
	}
}

func fromItem(it item) *pb.Match {
	rallies := make([]*pb.Rally, len(it.Rallies))
	for i, r := range it.Rallies {
		rallies[i] = &pb.Rally{Number: r.Number, Winner: r.Winner, Source: r.Source, Call: r.Call, Side: r.Side,
			HasSpot: r.HasSpot, XM: r.XM, YM: r.YM, Line: r.Line}
	}
	return &pb.Match{
		MatchId: it.MatchID, Date: it.Date, Replay: it.Replay, FirstServer: it.FirstServer,
		ScoreA: it.ScoreA, ScoreB: it.ScoreB, Winner: it.Winner, GameOver: it.GameOver,
		Recording: it.Recording, Rallies: rallies,
	}
}

func key(id string) map[string]types.AttributeValue {
	return map[string]types.AttributeValue{"match_id": &types.AttributeValueMemberS{Value: id}}
}

func (d *DynamoStore) Save(ctx context.Context, match *pb.Match) error {
	values, err := attributevalue.MarshalMap(toItem(match))
	if err != nil {
		return err
	}
	_, err = d.client.PutItem(ctx, &dynamodb.PutItemInput{TableName: aws.String(d.table), Item: values})
	return err
}

func (d *DynamoStore) Get(ctx context.Context, id string) (*pb.Match, error) {
	output, err := d.client.GetItem(ctx, &dynamodb.GetItemInput{TableName: aws.String(d.table), Key: key(id)})
	if err != nil {
		return nil, err
	}
	if output.Item == nil {
		return nil, fmt.Errorf("%w: %s", ErrNotFound, id)
	}
	var it item
	if err := attributevalue.UnmarshalMap(output.Item, &it); err != nil {
		return nil, err
	}
	return fromItem(it), nil
}

// List reads every match without its calls. A scan is fine for one
// person's games: a few hundred small items.
func (d *DynamoStore) List(ctx context.Context) ([]*pb.MatchSummary, error) {
	input := &dynamodb.ScanInput{
		TableName:                aws.String(d.table),
		ProjectionExpression:     aws.String("match_id, #d, replay, score_a, score_b, winner, game_over, rally_count, recording"),
		ExpressionAttributeNames: map[string]string{"#d": "date"}, // date is a reserved word
	}
	var summaries []*pb.MatchSummary
	paginator := dynamodb.NewScanPaginator(d.client, input)
	for paginator.HasMorePages() {
		page, err := paginator.NextPage(ctx)
		if err != nil {
			return nil, err
		}
		var items []item
		if err := attributevalue.UnmarshalListOfMaps(page.Items, &items); err != nil {
			return nil, err
		}
		for _, it := range items {
			summary := summaryOf(fromItem(it))
			summary.RallyCount = it.RallyCount
			summaries = append(summaries, summary)
		}
	}
	return summaries, nil
}

func (d *DynamoStore) SetRecording(ctx context.Context, id, recording string) error {
	_, err := d.client.UpdateItem(ctx, &dynamodb.UpdateItemInput{
		TableName:                 aws.String(d.table),
		Key:                       key(id),
		UpdateExpression:          aws.String("SET recording = :recording"),
		ConditionExpression:       aws.String("attribute_exists(match_id)"),
		ExpressionAttributeValues: map[string]types.AttributeValue{":recording": &types.AttributeValueMemberS{Value: recording}},
	})
	var missing *types.ConditionalCheckFailedException
	if errors.As(err, &missing) {
		return fmt.Errorf("%w: %s", ErrNotFound, id)
	}
	return err
}
