package com.crazymotives;

import com.crazymotives.config.CrazymotivesConfig;
import com.crazymotives.speed.SpeedPipeline;
import com.crazymotives.speed.TieredMinecart;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.vehicle.minecart.Minecart;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;

/**
 * A golden minecart: a tier-2 cart that moves 5x faster than a regular
 * minecart, and faster still on a boosted track (high-speed rail, ballast).
 *
 * <p>The speed itself is <em>not</em> computed here - every modifier in the mod
 * goes through {@link SpeedPipeline#maxSpeedFor}. This class only declares its
 * tier via {@link TieredMinecart}.
 *
 * <p>The golden minecart is always put on the new movement system (see
 * {@code AbstractMinecartMixin}); the classic one cannot handle more than one
 * block of movement per tick and derails on slopes.
 */
public class GoldenMinecart extends Minecart implements TieredMinecart {

	public GoldenMinecart(EntityType<?> type, Level level) {
		super(type, level);
	}

	/** 5x the speed of a normal minecart (configurable). */
	@Override
	public double speedMultiplier() {
		return CrazymotivesConfig.get().goldenMinecartMultiplier;
	}

	/** The golden cart tops out at 8 blocks/tick - below diamond (11) and netherite (14). */
	@Override
	public double maxBlocksPerTick() {
		return 8.0;
	}

	@Override
	protected double getMaxSpeed(ServerLevel level) {
		return SpeedPipeline.maxSpeedFor(this, level, super.getMaxSpeed(level));
	}

	@Override
	protected Item getDropItem() {
		return ModItems.GOLDEN_MINECART;
	}

	@Override
	public ItemStack getPickResult() {
		return new ItemStack(ModItems.GOLDEN_MINECART);
	}
}
