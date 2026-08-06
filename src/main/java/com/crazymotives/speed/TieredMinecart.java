package com.crazymotives.speed;

/**
 * Implemented by minecart entities that have a tiered speed multiplier.
 */
public interface TieredMinecart {
	/** The speed multiplier this minecart applies relative to a vanilla minecart. */
	double speedMultiplier();
}
