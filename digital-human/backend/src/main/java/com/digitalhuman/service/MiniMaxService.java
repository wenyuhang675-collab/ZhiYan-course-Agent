package com.digitalhuman.service;

import com.digitalhuman.config.MiniMaxProperties;
import com.digitalhuman.dto.ChatRequest;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestTemplate;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

@Service
public class MiniMaxService {

    private final MiniMaxProperties properties;
    private final RestTemplate restTemplate;
    private final ObjectMapper objectMapper;

    public MiniMaxService(MiniMaxProperties properties) {
        this.properties = properties;
        
        SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(30000);
        factory.setReadTimeout(60000);
        
        this.restTemplate = new RestTemplate(factory);
        this.objectMapper = new ObjectMapper();
    }

    public String chat(List<ChatRequest.Message> messages) {
        String url = "https://api.minimax.chat/v1/text/chatcompletion_v2";

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        headers.set("Authorization", "Bearer " + properties.getApiKey());

        Map<String, Object> requestBody = new HashMap<>();
        requestBody.put("model", properties.getModel());

        List<Map<String, Object>> messagesList = new ArrayList<>();
        for (ChatRequest.Message msg : messages) {
            Map<String, Object> message = new HashMap<>();
            message.put("role", msg.getRole());
            message.put("content", msg.getContent());
            messagesList.add(message);
        }
        requestBody.put("messages", messagesList);
        requestBody.put("max_tokens", properties.getMaxTokens());
        requestBody.put("temperature", properties.getTemperature());

        HttpEntity<Map<String, Object>> entity = new HttpEntity<>(requestBody, headers);

        try {
            System.out.println("Sending request to MiniMax API...");
            System.out.println("URL: " + url);
            System.out.println("Model: " + properties.getModel());
            
            ResponseEntity<String> response = restTemplate.postForEntity(url, entity, String.class);
            
            System.out.println("Response status: " + response.getStatusCode());

            if (response.getStatusCode().is2xxSuccessful() && response.getBody() != null) {
                String responseBody = response.getBody();
                System.out.println("Response body length: " + responseBody.length());
                
                JsonNode rootNode = objectMapper.readTree(responseBody);
                
                JsonNode baseRespNode = rootNode.path("base_resp");
                if (baseRespNode.has("status_code")) {
                    int statusCode = baseRespNode.get("status_code").asInt();
                    if (statusCode != 0) {
                        String statusMsg = baseRespNode.has("status_msg") ? 
                            baseRespNode.get("status_msg").asText() : "Unknown error";
                        return "API Error: " + statusMsg;
                    }
                }
                
                JsonNode choicesNode = rootNode.path("choices");
                if (choicesNode.isArray() && choicesNode.size() > 0) {
                    JsonNode firstChoice = choicesNode.get(0);
                    JsonNode messageNode = firstChoice.path("message");
                    if (messageNode.has("content")) {
                        String content = messageNode.get("content").asText();
                        System.out.println("Extracted content: " + content);
                        return content;
                    }
                }
            }

            return "Sorry, I cannot answer your question right now.";
        } catch (Exception e) {
            System.err.println("Error occurred: " + e.getClass().getName() + ": " + e.getMessage());
            e.printStackTrace();
            return "Sorry, an error occurred: " + e.getMessage();
        }
    }
}
