package com.sentitrend.boundary;

import com.sentitrend.control.TextPreprocessor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestTemplate;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 边界类：单条文本分析（演示与调试用）。
 * 把一段任意文本依次送到算法服务的 /segment 与 /sentiment，
 * 让使用者能在页面上直接看到“清洗 → 分词 → 级联判定”的完整中间结果。
 * 密钥只存在算法服务的环境变量里，后端不接触。
 */
@RestController
@RequestMapping("/api/analyze")
public class TextAnalysisController {

    private static final int MAX_TEXT_LENGTH = 2000;

    private final TextPreprocessor preprocessor;
    private final RestTemplate restTemplate;

    @Value("${algo.base-url:http://localhost:8000}")
    private String algoBaseUrl;

    public TextAnalysisController(TextPreprocessor preprocessor) {
        this.preprocessor = preprocessor;
        SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(3000);
        factory.setReadTimeout(60000);
        this.restTemplate = new RestTemplate(factory);
    }

    @PostMapping
    public Map<String, Object> analyze(@RequestBody Map<String, String> body) {
        String text = body.getOrDefault("text", "").trim();
        Map<String, Object> result = new LinkedHashMap<>();
        if (text.isEmpty()) {
            result.put("error", "请输入要分析的文本");
            return result;
        }
        if (text.length() > MAX_TEXT_LENGTH) {
            text = text.substring(0, MAX_TEXT_LENGTH);
        }

        String normalized = preprocessor.normalize(text);
        result.put("text", text);
        result.put("normalized", normalized);

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        try {
            Map<String, Object> segment = restTemplate.postForObject(
                    algoBaseUrl + "/segment",
                    new HttpEntity<>(Map.of("text", normalized), headers), Map.class);
            Object tokens = segment == null ? null : segment.get("tokens");
            result.put("tokens", tokens instanceof List ? tokens : List.of());

            Map<String, Object> sentiment = restTemplate.postForObject(
                    algoBaseUrl + "/sentiment",
                    new HttpEntity<>(Map.of("text", normalized, "postId", "manual"), headers), Map.class);
            result.put("sentiment", sentiment);
            result.put("algoAvailable", true);
        } catch (Exception e) {
            result.put("algoAvailable", false);
            result.put("error", "算法服务不可用：" + e.getMessage());
        }
        return result;
    }
}
