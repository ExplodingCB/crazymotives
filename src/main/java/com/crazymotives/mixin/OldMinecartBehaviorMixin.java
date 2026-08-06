package com.crazymotives.mixin;

import com.crazymotives.block.HighSpeedRailBlock;
import net.minecraft.world.entity.vehicle.minecart.OldMinecartBehavior;
import net.minecraft.world.level.block.state.BlockState;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/**
 * Same powered-rail fix as in {@link NewMinecartBehaviorMixin}, but for the
 * classic movement system - that is what ordinary vanilla minecarts use in a
 * default 26.2 world, and they should be boosted by a high-speed rail too.
 */
@Mixin(OldMinecartBehavior.class)
public abstract class OldMinecartBehaviorMixin {

	@Redirect(
			method = "moveAlongTrack",
			at = @At(
					value = "INVOKE",
					target = "Lnet/minecraft/world/level/block/state/BlockState;is(Ljava/lang/Object;)Z"))
	private boolean crazymotives$boostOnHighSpeedRail(BlockState state, Object block) {
		return HighSpeedRailBlock.isPoweredRailLike(state, block);
	}
}
