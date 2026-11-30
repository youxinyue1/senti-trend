package com.sentitrend.entity;

import java.time.LocalDateTime;

/**
 * 实体类：话题（对应 topic 表，表4-11）
 */
public class Topic {

    private Long topicId;
    private String name;
    private Double heat;
    private Double posRatio;
    private Double negRatio;
    private Integer postCount;
    private LocalDateTime firstSeen;
    private LocalDateTime lastSeen;
    private String status;

    public Long getTopicId() { return topicId; }
    public void setTopicId(Long topicId) { this.topicId = topicId; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
    public Double getHeat() { return heat; }
    public void setHeat(Double heat) { this.heat = heat; }
    public Double getPosRatio() { return posRatio; }
    public void setPosRatio(Double posRatio) { this.posRatio = posRatio; }
    public Double getNegRatio() { return negRatio; }
    public void setNegRatio(Double negRatio) { this.negRatio = negRatio; }
    public Integer getPostCount() { return postCount; }
    public void setPostCount(Integer postCount) { this.postCount = postCount; }
    public LocalDateTime getFirstSeen() { return firstSeen; }
    public void setFirstSeen(LocalDateTime firstSeen) { this.firstSeen = firstSeen; }
    public LocalDateTime getLastSeen() { return lastSeen; }
    public void setLastSeen(LocalDateTime lastSeen) { this.lastSeen = lastSeen; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
}
