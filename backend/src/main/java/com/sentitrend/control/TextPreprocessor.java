package com.sentitrend.control;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestTemplate;

import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;

/**
 * 控制类：文本预处理（对应类清单 TextPreprocessor）
 * 规范化在本地完成，分词调用算法服务 /segment（HTTP 解耦）。
 */
@Component
public class TextPreprocessor {

    private static final Pattern URL = Pattern.compile("https?://\\S+");
    private static final Pattern MENTION = Pattern.compile("@[\\w\\u4e00-\\u9fa5]+");
    private static final Pattern TAG = Pattern.compile("#([^#]+)#");
    private static final Pattern NON_WORD = Pattern.compile("[^\\w\\u4e00-\\u9fa5 ]+");
    private static final Pattern SPACES = Pattern.compile("\\s+");

    private final RestTemplate restTemplate = new RestTemplate();

    @Value("${algo.base-url:http://localhost:8000}")
    private String algoBaseUrl;

    /**
     * 文本规范化：去URL、@提及、话题标记符号、表情与多余空白。
     * 话题标记保留内部文字（如 #考研# → 考研），因为其对聚类有价值。
     */
    public String normalize(String text) {
        if (text == null) return "";
        String t = URL.matcher(text).replaceAll(" ");
        t = MENTION.matcher(t).replaceAll(" ");
        t = TAG_KEEP(t);
        t = NON_WORD.matcher(t).replaceAll(" ");
        return SPACES.matcher(t).replaceAll(" ").trim();
    }

    private String TAG_KEEP(String t) {
        return TAG.matcher(t).replaceAll("$1");
    }

    /** 调用算法服务分词；服务不可用时退化为按字二元切分，保证链路不中断 */
    @SuppressWarnings("unchecked")
    public List<String> segment(String text) {
        try {
            HttpHeaders headers = new HttpHeaders();
            headers.setContentType(MediaType.APPLICATION_JSON);
            HttpEntity<Map<String, String>> req = new HttpEntity<>(Map.of("text", text), headers);
            Map<String, Object> resp = restTemplate.postForObject(
                    algoBaseUrl + "/segment", req, Map.class);
            if (resp != null && resp.get("tokens") instanceof List) {
                return (List<String>) resp.get("tokens");
            }
        } catch (Exception ignored) {
            // 算法服务降级：见类清单容错约定
        }
        return bigramFallback(text);
    }

    private List<String> bigramFallback(String text) {
        String t = normalize(text).replace(" ", "");
        List<String> tokens = new java.util.ArrayList<>();
        for (int i = 0; i + 1 < t.length(); i++) {
            tokens.add(t.substring(i, i + 2));
        }
        return tokens;
    }
}
