@component
Feature: Trainer Workload Calculation
  As a Gym CRM System
  I want to calculate and track trainer monthly workloads
  So that trainer monthly hours are accurately recorded and updated

  @positive
  Scenario: Successfully add training duration for a trainer
    Given a trainer with username "john.trainer"
    When an "ADD" training request is received for date "2026-09-15" with duration 90 minutes
    Then the total workload for trainer "john.trainer" in year 2026 month 9 should be 90 minutes

  @positive
  Scenario: Successfully deduct training duration for a trainer
    Given a trainer with username "john.trainer"
    When an "ADD" training request is received for date "2026-09-15" with duration 90 minutes
    And a "DELETE" training request is received for date "2026-09-20" with duration 30 minutes
    Then the total workload for trainer "john.trainer" in year 2026 month 9 should be 60 minutes

  @negative
  Scenario: Attempting to deduct duration from non-existing trainer should not create a record
    Given a trainer with username "unknown.trainer"
    When a "DELETE" training request is received for date "2026-09-15" with duration 60 minutes
    Then the total workload for trainer "unknown.trainer" in year 2026 month 9 should be 0 minutes
