package com.example.gymcrm.cucumber;

import org.springframework.boot.test.context.SpringBootTest;

import io.cucumber.spring.CucumberContextConfiguration;

@CucumberContextConfiguration
@SpringBootTest(properties = { "eureka.client.enabled=false", "spring.jms.listener.auto-startup=false"})

public class CucumberSpringConfiguration {
}
