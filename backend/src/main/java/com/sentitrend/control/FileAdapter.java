package com.sentitrend.control;

import org.springframework.stereotype.Component;

import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.List;

/**
 * 控制类：CSV 文件适配器（对应类清单 FileAdapter）
 * CSV 列序：post_id,platform,content,publish_time,like_count
 * 游标语义：只返回 publish_time 晚于 since 的行，实现增量拉取。
 */
@Component
public class FileAdapter implements DataSourceAdapter {

    private static final DateTimeFormatter FMT = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss");

    /** 数据源记录的 endpoint 即 CSV 文件路径 */
    private final Path csvPath;

    public FileAdapter() {
        this.csvPath = null;
    }

    public FileAdapter(Path csvPath) {
        this.csvPath = csvPath;
    }

    @Override
    public List<RawPost> fetch(String keyword, LocalDateTime since) throws IOException {
        return fetchFrom(csvPath, keyword, since);
    }

    public List<RawPost> fetchFrom(Path path, String keyword, LocalDateTime since) throws IOException {
        List<RawPost> result = new ArrayList<>();
        try (BufferedReader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            String line = reader.readLine(); // 跳过表头
            while ((line = reader.readLine()) != null) {
                if (line.isBlank()) continue;
                // content 列可能含逗号，用带引号字段的简易解析
                String[] cols = parseCsvLine(line);
                if (cols.length < 5) continue;
                LocalDateTime publishTime = LocalDateTime.parse(cols[3].trim(), FMT);
                if (since != null && !publishTime.isAfter(since)) continue;
                String content = cols[2].trim();
                if (keyword != null && !keyword.isBlank() && !content.contains(keyword)) continue;
                int like = 0;
                try { like = Integer.parseInt(cols[4].trim()); } catch (NumberFormatException ignored) {}
                result.add(new RawPost(cols[0].trim(), cols[1].trim(), content, publishTime, like));
            }
        }
        return result;
    }

    /** 支持双引号包裹字段的简易 CSV 解析 */
    private String[] parseCsvLine(String line) {
        List<String> cols = new ArrayList<>();
        StringBuilder cur = new StringBuilder();
        boolean inQuotes = false;
        for (int i = 0; i < line.length(); i++) {
            char c = line.charAt(i);
            if (c == '"') {
                if (inQuotes && i + 1 < line.length() && line.charAt(i + 1) == '"') {
                    cur.append('"');
                    i++;
                } else {
                    inQuotes = !inQuotes;
                }
            } else if (c == ',' && !inQuotes) {
                cols.add(cur.toString());
                cur.setLength(0);
            } else {
                cur.append(c);
            }
        }
        cols.add(cur.toString());
        return cols.toArray(new String[0]);
    }
}
