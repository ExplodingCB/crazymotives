package com.crazymotives.speed;

/**
 * Implemented by minecart entities that have a tiered speed multiplier.
 */
public interface TieredMinecart {
	/** The speed multiplier this minecart applies relative to a vanilla minecart. */
	double speedMultiplier();

	/**
	 * Per-tier speed ceiling in blocks/tick. Defaults to "no tier-specific
	 * ceiling" (0 = fall back to the global config clamp).
	 */
	default double maxBlocksPerTick() {
		return 0.0;
	}
}
