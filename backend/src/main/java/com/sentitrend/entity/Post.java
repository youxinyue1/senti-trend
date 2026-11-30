package com.sentitrend.entity;

import java.time.LocalDateTime;

/**
 * 实体类：帖子（对应 post 表，表4-10）
 */
public class Post {

    private String postId;
    private Long topicId;
    private String platform;
    private String content;
    private LocalDateTime publishTime;
    private Integer likeCount;
    private Long simhash;
    private LocalDateTime createdAt;

    public String getPostId() { return postId; }
    public void setPostId(String postId) { this.postId = postId; }
    public Long getTopicId() { return topicId; }
    public void setTopicId(Long topicId) { this.topicId = topicId; }
    public String getPlatform() { return platform; }
    public void setPlatform(String platform) { this.platform = platform; }
    public String getContent() { return content; }
    public void setContent(String content) { this.content = content; }
    public LocalDateTime getPublishTime() { return publishTime; }
    public void setPublishTime(LocalDateTime publishTime) { this.publishTime = publishTime; }
    public Integer getLikeCount() { return likeCount; }
    public void setLikeCount(Integer likeCount) { this.likeCount = likeCount; }
    public Long getSimhash() { return simhash; }
    public void setSimhash(Long simhash) { this.simhash = simhash; }
    public LocalDateTime getCreatedAt() { return createdAt; }
    public void setCreatedAt(LocalDateTime createdAt) { this.createdAt = createdAt; }
}
