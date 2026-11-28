# AWS reference architectures

Each `*.yaml` file here is one evaluation case: a reference architecture published by
AWS, turned into a brief Clarchy can plan. `clarchy eval evals/aws` plans every brief,
maps the design to AWS and compares its services with the ones the reference shows
(`make eval` does the same with the rule-based planner).

## A case

```yaml
title: Serverless image handler            # the reference's own title
source: https://aws.amazon.com/...         # where the reference is published
provider: aws                              # optional, aws by default
brief: >                                   # requirements, in our own words
  A public website for 50,000 visitors a month that serves images resized on request
  ...
expected_services:                         # the services the reference diagram shows
  - Amazon CloudFront
  - AWS Lambda
  - Amazon S3
  - Amazon Aurora | Amazon RDS             # equivalents: either counts
```

## Rules for adding one

- **Only published references.** `source` is the page or PDF the services were read
  from, so anyone can check them.
- **Write the brief yourself.** Describe the problem the reference solves: who uses it,
  how much, what data, which rules apply. Don't copy the reference's text, and don't name
  the AWS services in the brief: the point is to see whether Clarchy chooses them.
- **List what the diagram shows**, one service per line, named as AWS names it. Leave out
  services the diagram only mentions in passing, and also:
  - the build-and-deploy toolchain (CloudFormation, CDK, CodePipeline, ECR...), which the
    score leaves out of the design too;
  - IAM and network plumbing (VPC, PrivateLink, NAT gateways);
  - features of a listed service (Glue Data Catalog, DynamoDB Streams);
  - parts the reference marks optional, and the channels users arrive through (Alexa,
    Amazon Connect).
- **One line per service the design must have.** A service on its own launch type is one
  line ("Amazon ECS on AWS Fargate"). Where the reference offers a choice ("Kinesis Data
  Streams or Amazon MSK"), list the options as equivalents and say why in a comment.
- **Check the source is live** before adding a case; drop a case whose page is gone.
- **Don't tune the brief to the score.** If Clarchy misses a service, that is the finding:
  fix the planner, not the case.

## Baseline

`baseline.txt` holds the rule-based planner's recall over all cases. A test fails if a
change lowers it; a change that raises it raises the baseline in the same pull request.
`REPORT.md` is the latest `make eval` report.
