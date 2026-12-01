package com.sentitrend.control;

import java.time.LocalDateTime;

/**
 * 原始帖子（采集适配器的返回单元，未清洗、未入库）
 */
public class RawPost {

    private String postId;
    private String platform;
    private String content;
    private LocalDateTime publishTime;
    private int likeCount;

    public RawPost() {}

    public RawPost(String postId, String platform, String content,
                   LocalDateTime publishTime, int likeCount) {
        this.postId = postId;
        this.platform = platform;
        this.content = content;
        this.publishTime = publishTime;
        this.likeCount = likeCount;
    }

    public String getPostId() { return postId; }
    public void setPostId(String postId) { this.postId = postId; }
    public String getPlatform() { return platform; }
    public void setPlatform(String platform) { this.platform = platform; }
    public String getContent() { return content; }
    public void setContent(String content) { this.content = content; }
    public LocalDateTime getPublishTime() { return publishTime; }
    public void setPublishTime(LocalDateTime publishTime) { this.publishTime = publishTime; }
    public int getLikeCount() { return likeCount; }
    public void setLikeCount(int likeCount) { this.likeCount = likeCount; }
}
