package com.sentitrend.control;

import org.junit.jupiter.api.Test;
import org.springframework.test.util.ReflectionTestUtils;

import java.util.Arrays;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class TextPreprocessorTest {

    private final TextPreprocessor preprocessor = new TextPreprocessor();

    @Test
    void normalizeRemovesUrlMentionAndEmoji() {
        String text = "食堂又涨价了 https://t.cn/A6abc @张三 😡 学生意见很大";
        String normalized = preprocessor.normalize(text);
        assertFalse(normalized.contains("http"));
        assertFalse(normalized.contains("@"));
        assertFalse(normalized.contains("😡"));
        assertTrue(normalized.contains("食堂又涨价了"));
        assertTrue(normalized.contains("学生意见很大"));
    }

    @Test
    void normalizeKeepsTopicText() {
        // #话题# 只剥掉 # 号，内部文字保留（对聚类有价值）
        assertEquals("食堂涨价", preprocessor.normalize("#食堂涨价#"));
    }

    @Test
    void normalizeHandlesNullAndBlank() {
        assertEquals("", preprocessor.normalize(null));
        assertEquals("", preprocessor.normalize("   "));
    }

    @Test
    void bigramFallbackStillReturnsTokens() {
        // 指向不可达端口，强制走降级分支：4 个字应切成 3 个二元词
        ReflectionTestUtils.setField(preprocessor, "algoBaseUrl", "http://127.0.0.1:1");
        List<String> tokens = preprocessor.segment("食堂涨价");
        assertEquals(Arrays.asList("食堂", "堂涨", "涨价"), tokens);
    }
}
