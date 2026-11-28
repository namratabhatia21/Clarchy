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
  services the diagram only mentions in passing.
- **Don't tune the brief to the score.** If Clarchy misses a service, that is the finding:
  fix the planner, not the case.
