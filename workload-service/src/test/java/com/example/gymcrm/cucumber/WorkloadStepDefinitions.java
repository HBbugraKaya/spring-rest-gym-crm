package com.example.gymcrm.cucumber;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.LocalDate;

import org.springframework.beans.factory.annotation.Autowired;

import com.example.gymcrm.repository.TrainerWorkloadRepository;
import com.example.gymcrm.service.TrainerWorkloadService;
import com.example.gymcrm.web.dto.ActionType;
import com.example.gymcrm.web.dto.TrainerWorkloadRequest;

import io.cucumber.java.en.Given;
import io.cucumber.java.en.Then;
import io.cucumber.java.en.When;

public class WorkloadStepDefinitions {

    @Autowired
    private TrainerWorkloadService service;

    @Autowired
    private TrainerWorkloadRepository repository;

    private String currentTrainer;

    @Given("a trainer with username {string}")
    public void aTrainerWithUsername(String username) {
        this.currentTrainer = username;

        repository.deleteById(username);
    }

    @When("an {string} training request is received for date {string} with duration {int} minutes")
    @When("a {string} training request is received for date {string} with duration {int} minutes")
    public void receiveTrainingRequest(String action, String dateStr, int duration) {
        TrainerWorkloadRequest request = new TrainerWorkloadRequest(
                this.currentTrainer,
                "John",
                "Trainer",
                true,
                LocalDate.parse(dateStr),
                duration,
                ActionType.valueOf(action));

        service.processWorkload(request);
    }

    @Then("the total workload for trainer {string} in year {int} month {int} should be {int} minutes")
    public void totalWorkloadShouldBe(String username, int year, int month, int expectedMinutes) {
        int actualMinutes = service.getMonthlyDuration(username, year, month);
        assertEquals(expectedMinutes, actualMinutes);
    }
}
