package com.crazymotives.speed;

import net.minecraft.core.BlockPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.state.BlockState;

/**
 * Implemented by any rail block that grants a speed bonus to carts running on
 * it (high-speed rail, booster rails, ...).
 *
 * <p>This is the extension point for new track types: implement it on the block
 * and {@link TrackScanner} picks the bonus up automatically. Track bonuses do
 * not stack - the largest of the rail bonus and the ballast bonus wins.
 */
public interface SpeedRail {

	/**
	 * @param level the level, for state-dependent bonuses (e.g. powered only)
	 * @param pos   the rail's position
	 * @param state the rail's block state
	 * @return the multiplier, {@code 1.0} meaning "no bonus"
	 */
	double railSpeedMultiplier(Level level, BlockPos pos, BlockState state);
}
